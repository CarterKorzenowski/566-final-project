Your refactoring was applied and tested, and it does NOT preserve behavior.

1 tests passed before your change and fail now. The first ones:
- `tests.test_models::test_get_clean_message_list_flatten_messages_as_text`
```
AssertionError: assert 'Hello!' == 'Hello!\nHow are you?'
  
  - Hello!
  ?       -
  + Hello!
  - How are you?
def test_get_clean_message_list_flatten_messages_as_text():
        messages = [
            ChatMessage(role=MessageRole.USER, content=[{"type": "text", "text": "Hello!"}]),
            ChatMessage(role=MessageRole.USER, content=[{"type": "text", "text": "How are you?"}]),
        ]
        result = get_clean_message_list(messages, flatten_messages_as_text=True)
        assert len(result) == 1
        assert result[0]["role"] == "user"
>       assert result[0]["content"] == "Hello!\nHow are you?"
E       AssertionError: assert 'Hello!' == 'Hello!\nHow are you?'
E         
E         - Hello!
E         ?       -
E         + Hello!
E         - How are you?

tests/test_models.py:805: AssertionError
```

Send a corrected answer in the same format (both sections, complete code), written against the ORIGINAL function shown in the first message.