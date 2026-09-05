from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import ollama
import uvicorn
import hashlib
import time

app = FastAPI(title="Core Inference Microservice")
HOST= "https://ollama.gdgcloudsurabaya.org"
client = ollama.Client(host=HOST)

class InferenceRequest(BaseModel):
    prompt: str
    context_data: str

@app.post("/generate")
def core_inference(request: InferenceRequest):
    try:
        system_prompt = "You are a secure corporate AI. Answer the user's question based ONLY on the provided context."
        full_prompt = f"Context: {request.context_data}\n\nUser Question: {request.prompt}"

        response = client.chat(
            model='gemma2:2b',
            messages=[
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': full_prompt}
            ]
        )
        
        # FAILSAFE: Handles both older (dict) and newer (object) Ollama Python versions
        if isinstance(response, dict):
            generated_text = response['message']['content']
        else:
            generated_text = response.message.content
        
        # EU AI Act Article 50(2): Machine-readable marking
        timestamp = str(time.time())
        signature = hashlib.sha256(f"{generated_text}{timestamp}Gemma-Enterprise".encode()).hexdigest()
        
        return {
            "generated_text": generated_text,
            "eu_ai_act_compliance": {
                "article_50_2_machine_readable_marker": "true",
                "model_provenance": "gemma2:2b",
                "synthetic_signature": signature,
                "timestamp": timestamp
            }
        }
    except Exception as e:
        # If it crashes, send the exact error message back to the orchestrator
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8003)