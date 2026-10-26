import requests

url = "http://localhost:11434/api/generate"

data = {
    "model": "llama3.2:1b",
    "prompt": "Explain machine learning in one sentence.",
    "stream": False
}

response = requests.post(url, json=data)

print("Status:", response.status_code)
print("Response:", response.json()["response"])