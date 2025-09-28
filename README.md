# Skyward MCP

Gets your grades and schedule from Skyward and connects it to Claude Desktop.
A Model Context Protocol server that integrates with Skyward Family Access to retrieve grades, schedules, and attendance data.

---

## Purpose

This MCP server provides an interface for AI assistants to access student information from Skyward Family Access portals. 

## Features

- **`get_student_grades`** - Retrieve grades for a specific class or all classes
- **`get_class_list_by_period`** - Get list of classes for a specific period or all periods
- **`get_student_schedule`** - Get complete student schedule with periods, classes, teachers, and rooms
- **`get_attendance_summary`** - Retrieve attendance summary and recent attendance records

---

## Prerequisites

- Docker Desktop with MCP Toolkit enabled
- Docker MCP CLI plugin (`docker mcp` command)
- Valid Skyward Family Access credentials (username and password)
- Your school district's Skyward URL

## Installation

See the step-by-step instructions provided with the files.

## Setup

1. **Install Docker** (if you don't have it)
2. **Build the container:**
    ```bash
    docker build -t skyward-mcp-server .
    ```
3. **Add to Claude Desktop config** (`%APPDATA%\Claude\claude_desktop_config.json`):
    ```json
    {
      "mcpServers": {
        "skyward": {
          "command": "docker",
          "args": ["run", "-i", "--rm", "--env", "SKYWARD_URL", "--env", "SKYWARD_USERNAME", "--env", "SKYWARD_PASSWORD", "skyward-mcp-server:latest"],
          "env": {
            "SKYWARD_URL": "https://your-school-skyward-url.com/scripts/wsisa.dll/WService=whatever",
            "SKYWARD_USERNAME": "your-username",
            "SKYWARD_PASSWORD": "your-password"
          }
        }
      }
    }
    ```
4. **Restart Claude Desktop**

---

## Configuration

You'll need to set these environment variables through Docker secrets:

- **SKYWARD_URL** - Your district's Skyward URL (e.g., https://yourdistrict.skyward.com)
- **SKYWARD_USERNAME** - Your Skyward username
- **SKYWARD_PASSWORD** - Your Skyward password

---

## Usage

In Claude Desktop, you can ask:

- "What are my current grades in Biology?"
- "Show me my complete class schedule"
- "What classes do I have during 3rd period?"
- "Get my attendance summary for this month"
- "Show me all my grades across all classes"

Or use the MCP methods directly:

- `get_student_schedule()` - Your class schedule
- `get_grades_for_class(class_name)` - Grades for a specific class
- `get_class_list_by_period(period_number)` - Classes in a period
- `get_student_messages(limit)` - Messages from teachers
- `get_academic_history()` - Your academic history

---

## Development

### Local Testing

```bash
# Set environment variables for testing
export SKYWARD_URL="https://yourdistrict.skyward.com"
export SKYWARD_USERNAME="your-username"
export SKYWARD_PASSWORD="your-password"

# Run directly
python skyward_server.py

# Test MCP protocol
echo '{"jsonrpc":"2.0","method":"tools/list","id":1}' | python skyward_server.py
```
