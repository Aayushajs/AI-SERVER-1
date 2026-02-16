
from llama_cpp import Llama
import os

# YOUR FILE NAME (q4, not Q4_K_M)
model_path = "models/Phi-3-mini-4k-instruct-q4.gguf"

print("Loading model...")
print(f"File exists: {os.path.exists(model_path)}")
print(f"File size: {os.path.getsize(model_path) / 1024 / 1024:.0f} MB")

# Try to load (uses ~3.5GB RAM)
llm = Llama(
    model_path=model_path,
    n_ctx=2048,
    verbose=False
)

print("Model loaded successfully!")
print(f"Context size: {llm.n_ctx()}")

# Test simple generation
print("\nTesting generation...")
output = llm("Hello, how are you?", max_tokens=10)
print(f"Response: {output['choices'][0]['text']}")

print("\n✅ All tests passed!")