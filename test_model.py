print("Testing transformers...")

try:
    from transformers import pipeline
    print("✅ Import successful!")
    
    print("Loading T5-small model...")
    summarizer = pipeline("summarization", model="t5-small", device=-1)
    print("✅ Model loaded!")
    
    # Test it
    test_text = "summarize: The patient has severe headache for 2 days with nausea and sensitivity to light."
    result = summarizer(test_text, max_length=50, min_length=10)
    print("\n📝 Test Summary:")
    print(result[0]['summary_text'])
    
except ImportError as e:
    print(f"❌ Import failed: {e}")
except Exception as e:
    print(f"❌ Error: {e}")