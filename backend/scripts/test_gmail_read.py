"""Test script to authenticate with Gmail and list unread allowed inbox messages."""

from app.services.gmail import fetch_unread_messages

if __name__ == "__main__":
    messages = fetch_unread_messages()
    print(f"Found {len(messages)} allowed unread message(s):")
    for msg in messages:
        print(f"- [{msg['gmail_message_id']}] {msg['sender']} | {msg['subject']}")
