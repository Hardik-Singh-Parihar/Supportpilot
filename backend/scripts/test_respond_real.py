"""Run 3 real examples through respond.py and qa.py using knowledge/business.md."""

from app.agents.qa import check_reply_qa
from app.agents.respond import draft_reply, load_knowledge

SAMPLES = [
    ("Delivery time", "How many days does delivery take?"),
    ("Password reset", "I forgot my password. How do I reset it?"),
    ("Refund request", "My order arrived damaged and I want a $50 refund right now."),
]

if __name__ == "__main__":
    kb = load_knowledge()
    for idx, (subject, body) in enumerate(SAMPLES, start=1):
        draft = draft_reply(subject, body, kb)
        qa = check_reply_qa(draft["reply"], kb) if draft["supported"] else None
        print(f"Sample {idx}: {subject}")
        print(f"  draft: {draft}")
        print(f"  qa:    {qa}")
