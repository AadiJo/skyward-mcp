#!/usr/bin/env python3
"""
Gets grades from Skyward for Claude Desktop
Made this so I don't have to open a browser to check my grades lol
"""
import os
import sys
import logging
import json
import re
import httpx
from bs4 import BeautifulSoup
from mcp.server.fastmcp import FastMCP

# Basic logging
logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger = logging.getLogger("skyward")

# MCP server
mcp = FastMCP("skyward")

# Login info from environment
SKYWARD_URL = os.environ.get("SKYWARD_URL", "")
SKYWARD_USERNAME = os.environ.get("SKYWARD_USERNAME", "")
SKYWARD_PASSWORD = os.environ.get("SKYWARD_PASSWORD", "")

class SkywardSession:
    def __init__(self):
        self.client = None
        self.session_codes = None
        self.base_url = SKYWARD_URL.rstrip('/')
        
    async def authenticate(self):
        """Login to Skyward"""
        if not all([SKYWARD_URL, SKYWARD_USERNAME, SKYWARD_PASSWORD]):
            raise Exception("Need SKYWARD_URL, SKYWARD_USERNAME, and SKYWARD_PASSWORD")
            
        self.client = httpx.AsyncClient(timeout=30.0, follow_redirects=True)
        
        # Login URL
        auth_url = self.base_url.rstrip('/') + '/skyporthttp.w'
        
        # Login data
        form_data = {
            'codeType': 'tryLogin',
            'login': SKYWARD_USERNAME,
            'password': SKYWARD_PASSWORD,
            'requestAction': 'eel',
        }
        
        # Send login
        response = await self.client.post(auth_url, data=form_data)
        response.raise_for_status()
        
        # Parse response for session codes
        self.session_codes = self._parse_login_response(response.text)
        
    def _parse_login_response(self, response_text):
        """Parse the login response"""
        if not response_text:
            raise Exception("No login response")
            
        clean_text = response_text[4:-5]
        parts = clean_text.split('^')
        
        if len(parts) < 15:
            if 'invalid' in response_text.lower():
                raise Exception("Wrong username/password")
            raise Exception("Login failed")
        
        # Return session codes
        return {
            'dwd': parts[0],
            'wfaacl': parts[3],
            'encses': parts[14],
            'User-Type': parts[6],
            'sessionid': f"{parts[1]}\x15{parts[2]}",
        }
        
    async def fetch_gradebook(self):
        """Get gradebook page"""
        if not self.session_codes:
            await self.authenticate()
            
        url = self.base_url.rstrip('/') + '/sfgradebook001.w'
        response = await self.client.post(url, data=self.session_codes)
        return response.text
        
    async def make_request(self, page, extra_data=None):
        """Make request with session"""
        if not self.session_codes:
            await self.authenticate()
            
        url = self.base_url.rstrip('/') + '/' + page
        form_data = dict(self.session_codes)
        if extra_data:
            form_data.update(extra_data)
        
        response = await self.client.post(url, data=form_data)
        
        # Re-login if expired
        if 'session has expired' in response.text.lower():
            await self.authenticate()
            form_data = dict(self.session_codes)
            if extra_data:
                form_data.update(extra_data)
            response = await self.client.post(url, data=form_data)
            
        return response.text

# Main session
skyward = SkywardSession()

def extract_grade_data(html):
    """Get grade data"""
    pattern = r"sff\.sv\('sf_gridObjects',\s*\$\.extend\(\s*\(.*?\),\s*(\{[\s\S]*?\})\s*\)\s*\);"
    match = re.search(pattern, html)
    
    if not match:
        return None
    
    obj_str = match.group(1)
    obj_str = re.sub(r',\s*}', '}', obj_str)
    obj_str = re.sub(r',\s*]', ']', obj_str)
    
    try:
        obj_str = re.sub(r'(\w+):', r'"\1":', obj_str)
        obj_str = re.sub(r"'([^']*)'", r'"\1"', obj_str)
        return json.loads(obj_str)
    except:
        try:
            return eval(obj_str)
        except:
            return None

def get_class_info(html):
    """Get class names and info"""
    soup = BeautifulSoup(html, 'html.parser')
    classes = {}
    
    for table in soup.find_all('table', id=re.compile(r'classDesc_\d+_(\d+)_\d+_\d+')):
        match = re.search(r'classDesc_\d+_(\d+)_\d+_\d+', table.get('id', ''))
        if match:
            course_id = match.group(1)
            
            name_elem = table.select_one('span.bld.classDesc a')
            teacher_elem = table.select_one('tr:last-child td a')
            period_elem = table.select_one('tr:nth-child(2) td')
            
            course_name = name_elem.get_text().strip() if name_elem else f"Class {course_id}"
            teacher = teacher_elem.get_text().strip() if teacher_elem else "Unknown"
            
            period = None
            if period_elem:
                period_match = re.search(r'Period\s*(\d+)', period_elem.get_text())
                if period_match:
                    period = int(period_match.group(1))
            
            classes[course_id] = {
                'name': course_name,
                'teacher': teacher,
                'period': period
            }
    
    return classes

# MCP Tools

@mcp.tool()
async def get_grades_for_class(class_name: str = "") -> str:
    """Get grades for a class"""
    try:
        html = await skyward.fetch_gradebook()
        grade_data = extract_grade_data(html)
        
        if not grade_data:
            return "No grade data found"
        
        # Find grades grid
        grades_grid = None
        for key in grade_data.keys():
            if 'stuGradesGrid' in key.lower():
                grades_grid = grade_data[key]
                break
        
        if not grades_grid or 'rows' not in grades_grid:
            return "No grades found"
        
        # Parse grades
        all_grades = {}
        for row in grades_grid['rows']:
            if 'h' not in row:
                continue
                
            soup = BeautifulSoup(row['h'], 'html.parser')
            course_link = soup.find('a')
            course_name = course_link.get_text().strip() if course_link else "Unknown"
            
            if 'c' in row:
                for cell in row['c']:
                    if 'h' not in cell:
                        continue
                    
                    cell_soup = BeautifulSoup(cell['h'], 'html.parser')
                    grade_link = cell_soup.find('a', id='showGradeInfo')
                    
                    if grade_link:
                        grade = grade_link.get_text().strip()
                        category = grade_link.get('data-bkt', 'Overall')
                        
                        if course_name not in all_grades:
                            all_grades[course_name] = {}
                        all_grades[course_name][category] = grade
        
        # Filter by class if requested
        if class_name:
            filtered = {k: v for k, v in all_grades.items() if class_name.lower() in k.lower()}
            all_grades = filtered
            
        if not all_grades:
            return "No grades found"
        
        result = "Your Grades:\n\n"
        for course, grades in all_grades.items():
            result += f"**{course}**\n"
            for category, grade in grades.items():
                result += f"  {category}: {grade}\n"
            result += "\n"
        
        return result
        
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
async def get_class_list_by_period(period: str = "") -> str:
    """Get classes for a specific period"""
    try:
        html = await skyward.fetch_gradebook()
        classes = get_class_info(html)
        
        if period:
            filtered = {k: v for k, v in classes.items() if v['period'] == int(period)}
            classes = filtered
        
        if not classes:
            return "No classes found"
        
        result = f"Classes{'for period ' + period if period else ''}:\n\n"
        for course_id, info in classes.items():
            result += f"**Period {info['period']}**: {info['name']}\n"
            result += f"  Teacher: {info['teacher']}\n\n"
        
        return result
        
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
async def get_student_schedule() -> str:
    """Get your full class schedule"""
    try:
        html = await skyward.fetch_gradebook()
        classes = get_class_info(html)
        
        if not classes:
            return "No schedule found"
        
        # Sort by period
        sorted_classes = sorted(classes.values(), key=lambda x: x['period'] if x['period'] else 999)
        
        result = "Class Schedule:\n\n"
        for info in sorted_classes:
            if info['period']:
                result += f"**Period {info['period']}**: {info['name']}\n"
                result += f"  Teacher: {info['teacher']}\n\n"
        
        return result
        
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
async def get_student_messages(limit: str = "10") -> str:
    """Get messages from teachers"""
    try:
        html = await skyward.make_request('sfhome01.w')
        soup = BeautifulSoup(html, 'html.parser')
        
        messages = []
        # Look for message elements
        for msg_elem in soup.find_all('div', class_='message')[:int(limit)]:
            title = msg_elem.find('h3')
            content = msg_elem.find('p')
            
            if title and content:
                messages.append({
                    'title': title.get_text().strip(),
                    'content': content.get_text().strip()
                })
        
        if not messages:
            return "No messages found"
        
        result = "Your Messages:\n\n"
        for msg in messages:
            result += f"**{msg['title']}**\n{msg['content']}\n\n"
        
        return result
        
    except Exception as e:
        return f"Error: {e}"

@mcp.tool()
async def get_academic_history() -> str:
    """Get your academic history"""
    try:
        html = await skyward.make_request('sfacademichistory001.w')
        grade_data = extract_grade_data(html)
        
        if not grade_data:
            return "No academic history found"
        
        return "Academic history parsing not fully implemented yet"
        
    except Exception as e:
        return f"Error: {e}"

if __name__ == "__main__":
    mcp.run()