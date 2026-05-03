#!/usr/bin/env python3
"""
Interactive test script for manual comment predictions (offline mode).
This bypasses Gemini completely and uses only the offline rules.
"""

from model import classify_comment_offline

def main():
    print("=== Offline Comment Moderation Tester ===")
    print("Type comments to test (or 'exit' to quit)\n")
    
    # Show some examples first
    examples = [
        "muttal",
        "hello nice post",
        "you are an idiot",
        "loosu payale",
        "great work",
        "punda",
        "naye",
        "beautiful picture",
        "sethu po",
        "love this!",
    ]
    
    print("Example predictions:")
    print("-" * 50)
    for text in examples:
        result = classify_comment_offline(text)
        print(f"{text:20} -> {result}")
    print("-" * 50)
    print()
    
    # Interactive mode
    while True:
        try:
            comment = input("Enter comment: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting...")
            break
            
        if not comment:
            continue
            
        if comment.lower() in ['exit', 'quit', 'q']:
            print("Exiting...")
            break
            
        result = classify_comment_offline(comment)
        print(f"Prediction: {result}\n")

if __name__ == "__main__":
    main()
