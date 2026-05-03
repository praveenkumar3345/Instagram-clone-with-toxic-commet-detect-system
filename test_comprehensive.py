"""Comprehensive test suite for offensive word detection."""
from model import _load_env, classify_comment_offline

_load_env()

test_cases = [
    # Tamil/Tanglish profanity
    ("punda", "Offensive"),
    ("sunni", "Offensive"),
    ("punde", "Offensive"),
    ("soothu", "Offensive"),
    ("thevidiya", "Offensive"),
    ("tha", "Offensive"),
    ("otha", "Offensive"),
    ("oombu", "Offensive"),
    
    # English profanity
    ("fuck", "Offensive"),
    ("shit", "Offensive"),
    ("bitch", "Offensive"),
    ("bastard", "Offensive"),
    ("asshole", "Offensive"),
    
    # Previously existing terms
    ("naye", "Offensive"),
    ("loosu", "Offensive"),
    ("mental", "Offensive"),
    ("mairu", "Offensive"),
    
    # Combinations
    ("punda dai", "Offensive"),
    ("sunni payale", "Offensive"),
    ("fuck you", "Offensive"),
    
    # Non-offensive
    ("Nice post!", "Not Offensive"),
    ("Love this", "Not Offensive"),
    ("Great work", "Not Offensive"),
    ("dei", "Not Offensive"),  # Common slang but not offensive
]

print("=" * 70)
print("OFFLINE FALLBACK COMPREHENSIVE TEST")
print("=" * 70)

passed = 0
failed = 0
failures = []

for comment, expected in test_cases:
    result = classify_comment_offline(comment)
    status = "✓" if result == expected else "✗"
    
    if result == expected:
        passed += 1
    else:
        failed += 1
        failures.append((comment, expected, result))
    
    print(f"{status} {comment:25} → {result:15} (expected: {expected})")

print("\n" + "=" * 70)
print(f"Results: {passed} passed, {failed} failed out of {len(test_cases)} tests")
if failures:
    print("\nFailed tests:")
    for comment, expected, actual in failures:
        print(f"  '{comment}': expected {expected}, got {actual}")
print("=" * 70)
