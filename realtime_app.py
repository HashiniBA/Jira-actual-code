import panel as pn
import threading
import time
import sys
import queue
import re
import json
from io import StringIO
from dotenv import load_dotenv
from crew import BugAnalysisCrew

load_dotenv()
pn.extension('tabulator')

class RealTimeBugAnalysisApp:
    def __init__(self):
        self.crew = BugAnalysisCrew()
        self.agent_names = [
            "Bug Intelligence Specialist",
            "Context Intelligence Analyst", 
            "Code Forensics Architect",
            "Strategic Reporting Specialist"
        ]
        self.agent_outputs = {name: {"status": "⏳ Waiting", "final_answer": ""} for name in self.agent_names}
        self.final_results = ""
        self.current_output = ""
        self.comprehensive_report = ""
    
    def run_analysis_with_updates(self, agent_displays, final_results_display, status_text):
        try:
            status_text.object = "🔄 Running CrewAI analysis..."
            
            # Capture all output with real-time processing
            original_stdout = sys.stdout
            captured_output = StringIO()
            current_output = ""
            
            class OutputCapture:
                def __init__(self, original, capture, parent):
                    self.original = original
                    self.capture = capture
                    self.parent = parent
                
                def write(self, text):
                    self.original.write(text)
                    self.original.flush()
                    self.capture.write(text)
                    self.parent.current_output += text
                    # Check for comprehensive report output
                    self.parent.check_for_comprehensive_report(text)
                    # Check for final answers in real-time
                    self.parent.check_for_final_answers(agent_displays)
                
                def flush(self):
                    self.original.flush()
                    self.capture.flush()
            
            capture = OutputCapture(original_stdout, captured_output, self)
            
            try:
                sys.stdout = capture
                self.final_results = str(self.crew.run())
            finally:
                sys.stdout = original_stdout
            
            # Final update for any remaining agents
            self.extract_final_answers(self.current_output)
            for agent_name in self.agent_names:
                if not self.agent_outputs[agent_name]["final_answer"]:
                    # Extract relevant portion of final results for this agent
                    agent_result = self.extract_agent_result_from_final(agent_name, self.final_results)
                    self.agent_outputs[agent_name]["final_answer"] = agent_result
                self.agent_outputs[agent_name]["status"] = "✅ Completed"
                agent_displays[agent_name].object = self.format_agent_output(agent_name)
            
            # Format final results as structured text with comprehensive report
            formatted_final_results = self.format_final_answer(self.final_results)
            
            # Include comprehensive report if available
            if self.comprehensive_report:
                final_report = f"# 🚀 COMPREHENSIVE BUG ANALYSIS REPORT\n\n{self.comprehensive_report}\n\n---\n\n## Additional Analysis\n\n{formatted_final_results}"
            else:
                final_report = f"# 🚀 COMPREHENSIVE BUG ANALYSIS REPORT\n\n{formatted_final_results}"
            
            final_results_display.object = final_report
            status_text.object = "✅ All agents completed successfully!"
            
        except Exception as e:
            status_text.object = f"❌ Error: {str(e)}"
            for agent_name in self.agent_names:
                self.agent_outputs[agent_name]["status"] = "❌ Error"
                self.agent_outputs[agent_name]["final_answer"] = f"Error: {str(e)}"
                agent_displays[agent_name].object = self.format_agent_output(agent_name)
    
    def check_for_comprehensive_report(self, text):
        """Check for and capture comprehensive report output"""
        if "BUG RESOLUTION ACTION PLAN" in text or "generate_comprehensive_report" in text:
            # Look for the comprehensive report in recent output
            recent_output = self.current_output[-5000:]  # Last 5000 chars
            
            # Find the start of the comprehensive report
            report_start = recent_output.find("# 🎯 BUG RESOLUTION ACTION PLAN")
            if report_start == -1:
                report_start = recent_output.find("BUG RESOLUTION ACTION PLAN")
            
            if report_start != -1:
                # Extract the report (look for end markers)
                report_text = recent_output[report_start:]
                
                # Find natural end of report
                end_markers = ["\n\n## Agent:", "\n\nTask output:", "\n\n🚀 Crew:"]
                for marker in end_markers:
                    if marker in report_text:
                        report_text = report_text[:report_text.find(marker)]
                
                # Clean and store the report
                self.comprehensive_report = report_text.strip()
    
    def check_for_final_answers(self, agent_displays):
        
        # Look for final answers in current output
        final_answer_pattern = r'Final Answer:(.*?)(?=\n\n|Agent:|Task output:|$)'
        matches = re.findall(final_answer_pattern, self.current_output, re.DOTALL)
        
        # Update agents as their final answers become available
        agent_keywords = {
            "Bug Intelligence Specialist": ["bug intelligence", "jira", "bug collection", "bug collector", "senior bug"],
            "Context Intelligence Analyst": ["context intelligence", "context analysis", "relationship", "context enricher", "master context", "bugs analysed", "bug analysed"],
            "Code Forensics Architect": ["code forensics", "forensics", "solution architect", "analysis agent", "elite code"],
            "Strategic Reporting Specialist": ["strategic reporting", "reporting", "comprehensive report", "reporting agent", "master strategic"]
        }
        
        # Check which agent's final answer we just got
        recent_output = self.current_output[-4000:]  # Last 4000 chars
        
        # Look for final answers in order of agent execution
        if "Final Answer:" in recent_output:
            # Find all final answer positions
            final_positions = []
            start = 0
            while True:
                pos = recent_output.find("Final Answer:", start)
                if pos == -1:
                    break
                final_positions.append(pos)
                start = pos + 1
            
            # Process each final answer
            for pos in final_positions:
                final_answer_text = recent_output[pos:]
                
                # Clean up the answer (stop at next section)
                end_markers = ["\n\nAgent:", "\n\nTask output:", "\n\n🚀 Crew:", "\n\n##"]
                for marker in end_markers:
                    if marker in final_answer_text:
                        final_answer_text = final_answer_text[:final_answer_text.find(marker)]
                
                # Determine which agent this belongs to
                for agent_name, keywords in agent_keywords.items():
                    if not self.agent_outputs[agent_name]["final_answer"]:
                        # Check context around the final answer (500 chars before and after)
                        context_start = max(0, pos - 500)
                        context_end = min(len(recent_output), pos + len(final_answer_text) + 500)
                        context = recent_output[context_start:context_end].lower()
                        
                        # Check if this final answer belongs to this agent
                        keyword_found = False
                        for keyword in keywords:
                            if keyword.lower() in context:
                                keyword_found = True
                                break
                        
                        if keyword_found:
                            # Format the final answer as structured text
                            formatted_answer = self.format_final_answer(final_answer_text.strip())
                            self.agent_outputs[agent_name]["final_answer"] = formatted_answer
                            self.agent_outputs[agent_name]["status"] = "✅ Completed"
                            agent_displays[agent_name].object = self.format_agent_output(agent_name)
                            break
    
    def format_final_answer(self, raw_answer):
        """Convert JSON or raw output to structured text format"""
        
        # Remove "Final Answer:" prefix if present
        if raw_answer.startswith("Final Answer:"):
            raw_answer = raw_answer[13:].strip()
        
        # Try to parse as JSON first
        try:
            if raw_answer.strip().startswith('{') or raw_answer.strip().startswith('['):
                data = json.loads(raw_answer)
                return self.json_to_structured_text(data)
        except json.JSONDecodeError:
            pass
        
        # If not JSON, format as structured text
        return self.clean_text_output(raw_answer)
    
    def json_to_structured_text(self, data):
        """Convert JSON data to readable structured text"""
        if isinstance(data, dict):
            result = []
            for key, value in data.items():
                formatted_key = key.replace('_', ' ').title()
                if isinstance(value, (dict, list)):
                    result.append(f"## {formatted_key}")
                    result.append(self.json_to_structured_text(value))
                else:
                    result.append(f"**{formatted_key}:** {value}")
            return "\n\n".join(result)
        
        elif isinstance(data, list):
            result = []
            for i, item in enumerate(data, 1):
                if isinstance(item, dict):
                    result.append(f"### Item {i}")
                    result.append(self.json_to_structured_text(item))
                else:
                    result.append(f"• {item}")
            return "\n\n".join(result)
        
        return str(data)
    
    def clean_text_output(self, text):
        """Clean and format text output"""
        # Remove excessive whitespace
        text = re.sub(r'\n\s*\n\s*\n', '\n\n', text)
        
        # Format sections with headers
        text = re.sub(r'^([A-Z][A-Za-z\s]+):(?=\n)', r'## \1', text, flags=re.MULTILINE)
        
        # Format bullet points
        text = re.sub(r'^[-*]\s+', '• ', text, flags=re.MULTILINE)
        
        return text.strip()
    
    def extract_agent_result_from_final(self, agent_name, final_results):
        """Extract relevant portion of final results for specific agent"""
        # Map agent names to their likely content in final results
        agent_sections = {
            "Bug Intelligence Specialist": ["bug", "jira", "issue", "ticket"],
            "Context Intelligence Analyst": ["context", "relationship", "dependency", "link"],
            "Code Forensics Architect": ["code", "technical", "solution", "implementation"],
            "Strategic Reporting Specialist": ["report", "summary", "recommendation", "action"]
        }
        
        keywords = agent_sections.get(agent_name, [])
        
        # Try to find relevant sections in final results
        lines = final_results.split('\n')
        relevant_lines = []
        
        for line in lines:
            if any(keyword.lower() in line.lower() for keyword in keywords):
                relevant_lines.append(line)
        
        if relevant_lines:
            result = '\n'.join(relevant_lines[:10])  # Limit to first 10 relevant lines
            return self.format_final_answer(result)
        
        # Fallback to formatted portion of final results
        formatted_results = self.format_final_answer(final_results)
        return formatted_results[:1000] + "..." if len(formatted_results) > 1000 else formatted_results
    
    def extract_final_answers(self, full_output):
        # Final extraction for any missed agents using sequential order
        final_answer_pattern = r'Final Answer:(.*?)(?=\n\n🚀 Crew:|\n\nAgent:|\n\nTask output:|$)'
        matches = re.findall(final_answer_pattern, full_output, re.DOTALL)
        
        if matches:
            # Assign final answers to agents in execution order
            agent_list = list(self.agent_names)
            assigned_count = 0
            
            for match in matches:
                # Find the next agent that doesn't have a final answer
                while assigned_count < len(agent_list) and self.agent_outputs[agent_list[assigned_count]]["final_answer"]:
                    assigned_count += 1
                
                if assigned_count < len(agent_list):
                    formatted_answer = self.format_final_answer(match.strip())
                    self.agent_outputs[agent_list[assigned_count]]["final_answer"] = formatted_answer
                    assigned_count += 1
    
    def format_agent_output(self, agent_name):
        agent_data = self.agent_outputs[agent_name]
        
        if "Bug Intelligence" in agent_name:
            icon = "🔍"
            title = "Senior Bug Intelligence Specialist"
        elif "Context Intelligence" in agent_name:
            icon = "🔗"
            title = "Master Context Intelligence Analyst"
        elif "Code Forensics" in agent_name:
            icon = "🤖"
            title = "Elite Code Forensics and Solution Architect"
        elif "Strategic Reporting" in agent_name:
            icon = "📊"
            title = "Master Strategic Reporting Specialist"
        else:
            icon = "⚙️"
            title = agent_name
        
        final_answer = agent_data.get('final_answer', '')
        if final_answer:
            return f"""# {icon} {title}

## Status
**{agent_data['status']}**

## Analysis Results

{final_answer}

---
*Analysis completed successfully*
"""
        else:
            return f"""# {icon} {title}

## Status
**{agent_data['status']}**

## Progress
Waiting for analysis results...

---
*Agent is processing your request...*
"""
    
    def create_dashboard(self):
        run_button = pn.widgets.Button(name="🔍 Start Analysis", button_type="primary", width=200)
        status_text = pn.pane.Markdown("Ready to analyze bugs...", width=300)
        
        # Create individual displays for each agent
        agent_displays = {name: pn.pane.Markdown(self.format_agent_output(name)) for name in self.agent_names}
        
        final_results_display = pn.pane.Markdown(
            "**No results yet.** Click 'Start Analysis' to begin...",
            sizing_mode='stretch_width',
            height=400
        )
        
        def start_analysis(event):
            run_button.disabled = True
            
            # Reset all agent outputs
            for agent_name in self.agent_outputs:
                self.agent_outputs[agent_name] = {"status": "⏳ Waiting", "final_answer": ""}
                agent_displays[agent_name].object = self.format_agent_output(agent_name)
            
            # Reset current output and comprehensive report
            self.current_output = ""
            self.comprehensive_report = ""
            
            # Run analysis in separate thread
            thread = threading.Thread(
                target=self.run_analysis_with_updates,
                args=(agent_displays, final_results_display, status_text)
            )
            thread.daemon = True
            thread.start()
            
            # Re-enable button after analysis
            def enable_button():
                time.sleep(120)  # Increased timeout for longer analysis
                run_button.disabled = False
            
            threading.Thread(target=enable_button, daemon=True).start()
        
        run_button.on_click(start_analysis)
        
        return pn.template.MaterialTemplate(
            title="🐛 AI Bug Analysis Platform",
            sidebar=[
                pn.pane.Markdown("## Controls"),
                run_button,
                pn.pane.Markdown("## Status"),
                status_text
            ],
            main=[
                pn.Tabs(
                    ("🔍 Bug Intelligence", agent_displays["Bug Intelligence Specialist"]),
                    ("🔗 Context Analysis", agent_displays["Context Intelligence Analyst"]),
                    ("🤖 Code Forensics", agent_displays["Code Forensics Architect"]),
                    ("📊 Strategic Reporting", agent_displays["Strategic Reporting Specialist"]),
                    ("📋 Final Results", final_results_display)
                )
            ]
        )

def create_app():
    app = RealTimeBugAnalysisApp()
    return app.create_dashboard()

create_app().servable()