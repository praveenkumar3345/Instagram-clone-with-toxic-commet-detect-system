"""Quick test for specific offensive words."""
from model import _load_env, _get_gemini_model, classify_comment_debug, classify_comment_offline

_load_env()

test_words = ["punda", "sunni", "fuck", "punda dai", "sunni payale"]

print("=" * 60)
print("OFFLINE FALLBACK TEST (no Gemini)")
print("=" * 60)
for word in test_words:
    result = classify_comment_offline(word)
    print(f"{word:20} → {result}")

print("\n" + "=" * 60)
print("GEMINI + DEBUG TEST")
print("=" * 60)

try:
    model = _get_gemini_model()
    for word in test_words:
        details = classify_comment_debug(model, word)
        print(f"\nComment: {word}")
        print(f"  Label: {details['label']}")
        print(f"  Raw: {repr(details['raw'])}")
        print(f"  Parsed: {details['parsed']}")
        print(f"  Used offline fallback: {details.get('used_offline_fallback')}")
        if details.get('error'):
            print(f"  Error: {details['error']}")
except Exception as e:
    print(f"Gemini test failed: {e}")
