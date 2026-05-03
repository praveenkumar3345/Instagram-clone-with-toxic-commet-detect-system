"""Validation for the user's specific reported issue."""
from model import _load_env, classify_comment_offline

_load_env()

print("=" * 70)
print("VALIDATING FIX FOR USER-REPORTED ISSUE")
print("The user reported these words were predicting WRONGLY:")
print("  - punda")
print("  - sunni")  
print("  - fuck")
print("=" * 70)
print()

test_words = ["punda", "sunni", "fuck"]

print("BEFORE FIX: All three would return 'Not Offensive' (WRONG)")
print("AFTER FIX:")
print()

all_correct = True
for word in test_words:
    result = classify_comment_offline(word)
    is_correct = (result == "Offensive")
    status = "✓ CORRECT" if is_correct else "✗ STILL WRONG"
    print(f"  {word:10} → {result:15} {status}")
    all_correct = all_correct and is_correct

print()
if all_correct:
    print("✓ Issue RESOLVED: All offensive words now correctly detected!")
else:
    print("✗ Issue NOT resolved: Some words still predicting incorrectly")
print("=" * 70)
