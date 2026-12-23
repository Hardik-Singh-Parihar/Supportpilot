"""Run 5 fake sample emails through real Gemini classification."""

from app.agents.classify import classify_email

SAMPLES = [
    ("Where is my order?", "It has been 10 days and my package still hasn't arrived."),
    ("Damaged item", "The device arrived with a cracked screen. Please send a replacement."),
    ("Can't log in", "I reset my password twice but still get an access denied error in the app."),
    ("Double charge", "I was billed twice on my credit card for order #1234. Need a refund."),
    ("Great service!", "Just wanted to say thanks, the support team was super helpful."),
]

if __name__ == "__main__":
    for idx, (subject, body) in enumerate(SAMPLES, start=1):
        result = classify_email(subject, body)
        print(f"Sample {idx}: {subject} -> {result}")
