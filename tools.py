import os
import requests
from github import Github
import google.generativeai as genai
from crewai.tools import tool
from typing import Dict, List, Union, Any
import json
from datetime import datetime

@tool
def get_jira_bugs() -> str:
    """Fetch all open Bug issues from Jira project"""
    try:
        base_url = os.getenv('JIRA_URL')
        auth = (os.getenv('JIRA_EMAIL'), os.getenv('JIRA_API_TOKEN'))
        jql = 'project = "SCRUM" AND issuetype = Bug AND status != Done'
        
        response = requests.get(
            f"{base_url}/rest/api/3/search",
            params={'jql': jql, 'fields': 'key,summary,description,status,assignee,priority'},
            auth=auth
        )
        
        if response.status_code == 200:
            issues = response.json().get('issues', [])
            result = f"Found {len(issues)} open bugs:\n"
            for issue in issues:
                result += f"- {issue['key']}: {issue['fields']['summary']}\n"
            return result
        else:
            return f"Error fetching bugs: {response.status_code} - {response.text}"
    except Exception as e:
        return f"Error in get_jira_bugs: {str(e)}"

@tool
def get_jira_issue_details(issue_key: str) -> str:
    """Get detailed information for a specific Jira issue"""
    try:
        base_url = os.getenv('JIRA_URL')
        auth = (os.getenv('JIRA_EMAIL'), os.getenv('JIRA_API_TOKEN'))
        
        response = requests.get(
            f"{base_url}/rest/api/3/issue/{issue_key}",
            auth=auth
        )
        
        if response.status_code == 200:
            issue = response.json()
            fields = issue.get('fields', {})
            return f"Issue {issue_key}:\nSummary: {fields.get('summary', 'N/A')}\nDescription: {fields.get('description', 'N/A')}\nStatus: {fields.get('status', {}).get('name', 'N/A')}\nPriority: {fields.get('priority', {}).get('name', 'N/A')}"
        else:
            return f"Error fetching issue details: {response.status_code}"
    except Exception as e:
        return f"Error in get_jira_issue_details: {str(e)}"

@tool
def get_linked_jira_issues(issue_key: Union[str, dict, Any]) -> str:
    """Get all linked issues (tasks, stories, epics) for a Jira issue"""
    try:
        # Handle any input type
        if isinstance(issue_key, dict):
            issue_key = issue_key.get('value', '')
        elif not issue_key or issue_key == "None":
            return "No issue key provided"
        else:
            issue_key = str(issue_key)
            
        base_url = os.getenv('JIRA_URL')
        auth = (os.getenv('JIRA_EMAIL'), os.getenv('JIRA_API_TOKEN'))
        
        response = requests.get(
            f"{base_url}/rest/api/3/issue/{issue_key}?expand=issuelinks",
            auth=auth
        )
        
        if response.status_code == 200:
            links = response.json().get('fields', {}).get('issuelinks', [])
            if links:
                result = f"Linked issues for {issue_key}:\n"
                for link in links:
                    if 'outwardIssue' in link:
                        result += f"- {link['outwardIssue']['key']}: {link['outwardIssue']['fields']['summary']}\n"
                    if 'inwardIssue' in link:
                        result += f"- {link['inwardIssue']['key']}: {link['inwardIssue']['fields']['summary']}\n"
                return result
            else:
                return f"No linked issues found for {issue_key}"
        else:
            return f"Error fetching linked issues: {response.status_code}"
    except Exception as e:
        return f"Error in get_linked_jira_issues: {str(e)}"

@tool
def analyze_entire_codebase(bug_description: Union[str, dict, Any]) -> str:
    """Analyze GitHub repository codebase for bug-related files"""
    try:
        # Handle different input types
        if isinstance(bug_description, dict):
            bug_description = str(bug_description)
        elif not bug_description or bug_description == "None":
            bug_description = "General bug analysis"
        else:
            bug_description = str(bug_description)
        github = Github(os.getenv('GITHUB_TOKEN'))
        repo = github.get_repo(os.getenv('GITHUB_REPO'))
        
        result = f"Repository Analysis: {repo.full_name}\n"
        result += f"Language: {repo.language}\n"
        result += f"Last Updated: {repo.updated_at}\n\n"
        
        # Get recent commits
        commits = list(repo.get_commits()[:5])
        result += "Recent Commits:\n"
        for commit in commits:
            result += f"- {commit.sha[:8]}: {commit.commit.message[:50]}...\n"
        
        # Look for relevant files
        contents = repo.get_contents("")
        result += "\nRelevant Files Found:\n"
        
        for item in contents[:20]:  # Limit to prevent timeout
            if item.type == "file" and item.name.endswith(('.js', '.jsx', '.html', '.css')):
                result += f"- {item.name} ({item.size} bytes)\n"
                
                # Check for bug-related content
                bug_keywords = bug_description.lower().split()
                for keyword in bug_keywords:
                    if len(keyword) > 2 and keyword in item.name.lower():
                        result += f"  ⚠️ Potentially related to: {keyword}\n"
                        break
        
        return result
        
    except Exception as e:
        return f"GitHub analysis completed with limited data due to: {str(e)}"

@tool
def analyze_bug_with_gemini(bug_context: Union[str, dict, Any]) -> str:
    """Analyze bug context using Gemini AI and provide summary"""
    try:
        # Handle both string and dict inputs
        if isinstance(bug_context, dict):
            context_str = str(bug_context)
        elif isinstance(bug_context, str):
            context_str = bug_context
        else:
            context_str = str(bug_context)
        
        if not context_str or context_str == "None":
            return "No bug context provided for analysis"
        
        context_str = context_str[:1500]  # Limit context size
        
        genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        prompt = f"Analyze this software bug and provide a brief technical summary:\n\n{context_str[:500]}"
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"**AI Analysis (Fallback):**\n\nUnable to analyze the bug context due to: {str(e)}. Please review the bug details manually."

@tool
def generate_bug_solution(bug_context: Union[str, dict, Any]) -> str:
    """Generate step-by-step solution for the bug using Gemini AI"""
    try:
        # Handle both string and dict inputs
        if isinstance(bug_context, dict):
            context_str = str(bug_context)
        elif isinstance(bug_context, str):
            context_str = bug_context
        else:
            context_str = str(bug_context)
        
        if not context_str or context_str == "None":
            return "No bug context provided for solution generation"
        
        context_str = context_str[:1500]  # Limit context size
        
        genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        prompt = f"Provide step-by-step technical solution to fix this software bug:\n\n{context_str[:500]}"
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"**Technical Solution (Fallback):**\n\nUnable to generate specific solution due to: {str(e)}. Please analyze the bug manually and implement appropriate fixes."

@tool
def generate_comprehensive_report(analysis_data: Union[str, dict, Any]) -> str:
    """Generate actionable summary with step-by-step resolution plan"""
    
    # Handle different input types
    if isinstance(analysis_data, dict):
        analysis_data = str(analysis_data)
    elif not analysis_data or analysis_data == "None":
        analysis_data = "Bug analysis completed"
    else:
        analysis_data = str(analysis_data)
    
    report = f"""
# 🎯 BUG RESOLUTION ACTION PLAN
**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## 📋 ANALYSIS SUMMARY
{analysis_data[:1000]}

## 🚀 RECOMMENDED ACTIONS
1. **Investigate Root Cause** - Review the analysis above
2. **Implement Solution** - Apply the recommended technical fixes
3. **Test Thoroughly** - Verify the fix works across environments
4. **Deploy & Monitor** - Release and monitor for issues

## 📊 NEXT STEPS
- Assign developer to implement fixes
- Schedule testing phase
- Plan deployment timeline
- Set up monitoring alerts
"""
    
    return report

@tool
def add_jira_comment(issue_key: str, comment: str) -> str:
    """Add AI analysis comment to Jira issue"""
    try:
        base_url = os.getenv('JIRA_URL')
        auth = (os.getenv('JIRA_EMAIL'), os.getenv('JIRA_API_TOKEN'))
        
        data = {
            "body": {
                "content": [{
                    "content": [{"text": comment[:1000], "type": "text"}], 
                    "type": "paragraph"
                }], 
                "type": "doc", 
                "version": 1
            }
        }
        
        response = requests.post(
            f"{base_url}/rest/api/3/issue/{issue_key}/comment",
            json=data,
            auth=auth
        )
        
        if response.status_code == 201:
            return f"AI analysis comment added to {issue_key}"
        else:
            return f"Failed to add comment: {response.status_code} - {response.text}"
    except Exception as e:
        return f"Error adding comment: {str(e)}"