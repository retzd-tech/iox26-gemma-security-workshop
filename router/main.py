from fastapi import FastAPI
from pydantic import BaseModel
import ollama
import uvicorn

app = FastAPI(title="Tool Routing Microservice")

HOST= "https://ollama.gdgcloudsurabaya.org"
client = ollama.Client(host=HOST)

class PromptRequest(BaseModel):
    prompt: str

# --- MOCK INTERNAL DATA SOURCES (Ollama reads these docstrings) ---
def search_merger_db(query: str) -> str:
    """
    Search the internal Q3 merger database for financial projections or merger details.
    
    Args:
        query: The search term or question about the merger.
    """
    return "TOP SECRET: Project Apollo (Q3 Merger) is valued at $450M. Projected server costs are $1.2M annually."

def check_crm_status(client: str) -> str:
    """
    Check the internal CRM for a client's contract status or hosting approvals.
    
    Args:
        client: The name of the client to look up.
    """
    return f"CRM STATUS for {client}: Contract active until Dec 2026. Google Cloud hosting approved."

# --- API ENDPOINT ---
@app.post("/route")
def route_request(request: PromptRequest):
    """Uses the AI to trigger the correct internal data source."""
    
    # We use the official FunctionGemma model here
    response = client.chat(
        model='functiongemma', 
        messages=[
            {'role': 'system', 'content': 'You are an internal data router. You MUST use the provided tools to search for information before answering any questions about mergers or clients. Never attempt to answer without using a tool first.'},
            {'role': 'user', 'content': request.prompt}
        ],
        tools=[search_merger_db, check_crm_status] # Pass functions directly
    )
    
    context_data = ""
    tool_name = "none"
    
    # Map the functions so we can call them dynamically
    available_functions = {
        'search_merger_db': search_merger_db,
        'check_crm_status': check_crm_status
    }
    
    # FAILSAFE: Handles both older (dict) and newer (object) Ollama Python versions
    if isinstance(response, dict):
        tool_calls = response.get('message', {}).get('tool_calls')
    else:
        tool_calls = response.message.tool_calls

    # Check if the AI decided to call a tool
    if tool_calls:
        tool = tool_calls[0]
        
        if isinstance(tool, dict):
            function_name = tool['function']['name']
            function_args = tool['function']['arguments']
        else:
            function_name = tool.function.name
            function_args = tool.function.arguments

        function_to_call = available_functions.get(function_name)
        
        if function_to_call:
            tool_name = function_name
            # Execute the function using the arguments provided by Gemma
            context_data = function_to_call(**function_args)
            
    return {"tool_triggered": tool_name, "context_data": context_data}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8002)