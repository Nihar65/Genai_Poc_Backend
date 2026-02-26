from transformers import pipeline
# summarizer = pipeline("summarization", model="t5-small", device=-1)  # More general-purpose

def get_page_summary(text):
    input_len = len(text.split())
    max_len = min(60, input_len + 10)
    min_len = min(5, input_len // 2)
    
    # summary = summarizer([text], max_new_tokens=max_len, min_length=min_len, do_sample=False)
    return 'none'