===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Strategy** pattern to `get_clean_message_list` in `src/smolagents/models.py`
(cyclomatic complexity 16, cognitive complexity 45, 52 lines).
Why this target was chosen: Its image and text handling switches on conversion flags, so strategies for those modes could isolate the repeated mode-dependent behavior.

## How to apply Strategy here
- Define a small strategy interface (a base class or a Protocol) with the method(s) that differ between modes.
- Write one concrete strategy class per mode, each holding the code of one branch, unchanged.
- The target function picks the strategy once (from the same setting it used to test) and delegates to it.
- Keep defaults, error messages and the order of side effects exactly as they were.

## The function to refactor
```python
def get_clean_message_list(
    message_list: list[ChatMessage | dict],
    role_conversions: dict[MessageRole, MessageRole] | dict[str, str] = {},
    convert_images_to_image_urls: bool = False,
    flatten_messages_as_text: bool = False,
) -> list[dict[str, Any]]:
    """
    Creates a list of messages to give as input to the LLM. These messages are dictionaries and chat template compatible with transformers LLM chat template.
    Subsequent messages with the same role will be concatenated to a single message.

    Args:
        message_list (`list[ChatMessage | dict]`): List of chat messages. Mixed types are allowed.
        role_conversions (`dict[MessageRole, MessageRole]`, *optional* ): Mapping to convert roles.
        convert_images_to_image_urls (`bool`, default `False`): Whether to convert images to image URLs.
        flatten_messages_as_text (`bool`, default `False`): Whether to flatten messages as text.
    """
    output_message_list: list[dict[str, Any]] = []
    message_list = deepcopy(message_list)  # Avoid modifying the original list
    for message in message_list:
        if isinstance(message, dict):
            message = ChatMessage.from_dict(message)
        role = message.role
        if role not in MessageRole.roles():
            raise ValueError(f"Incorrect role {role}, only {MessageRole.roles()} are supported for now.")

        if role in role_conversions:
            message.role = role_conversions[role]  # type: ignore
        # encode images if needed
        if isinstance(message.content, list):
            for element in message.content:
                assert isinstance(element, dict), "Error: this element should be a dict:" + str(element)
                if element["type"] == "image":
                    assert not flatten_messages_as_text, f"Cannot use images with {flatten_messages_as_text=}"
                    if convert_images_to_image_urls:
                        element.update(
                            {
                                "type": "image_url",
                                "image_url": {"url": make_image_url(encode_image_base64(element.pop("image")))},
                            }
                        )
                    else:
                        element["image"] = encode_image_base64(element["image"])

        if len(output_message_list) > 0 and message.role == output_message_list[-1]["role"]:
            assert isinstance(message.content, list), "Error: wrong content:" + str(message.content)
            if flatten_messages_as_text:
                output_message_list[-1]["content"] += "\n" + message.content[0]["text"]
            else:
                for el in message.content:
                    if el["type"] == "text" and output_message_list[-1]["content"][-1]["type"] == "text":
                        # Merge consecutive text messages rather than creating new ones
                        output_message_list[-1]["content"][-1]["text"] += "\n" + el["text"]
                    else:
                        output_message_list[-1]["content"].append(el)
        else:
            if flatten_messages_as_text:
                content = message.content[0]["text"]
            else:
                content = message.content
            output_message_list.append(
                {
                    "role": message.role,
                    "content": content,
                }
            )
    return output_message_list
```

## Context
Imports at the top of the file:
```python
import json
import logging
import os
import re
import uuid
import warnings
from collections.abc import Generator
from copy import deepcopy
from dataclasses import asdict, dataclass
from enum import Enum
from threading import Thread
from typing import TYPE_CHECKING, Any
from .monitoring import TokenUsage
from .tools import Tool
from .utils import RateLimiter, Retrying, _is_package_available, encode_image_base64, make_image_url, parse_json_blob
```

Where it is called (keep these calls working):
src/smolagents/models.py:573: messages_as_dicts = get_clean_message_list(

## Rules (a script checks all of them; an answer that breaks one is rejected)
1. `get_clean_message_list` keeps its exact name, signature (parameters, defaults, type hints) and
   decorators. Callers must not need any change.
2. Behavior stays identical: the same return values, the same exception types with the same messages, the same order
   of side effects, the same logging and printing. Edge cases (empty input, None, unusual types) included.
3. The new version of `get_clean_message_list` must be clearly simpler (fewer branches).
4. New classes, functions and constants go in the "NEW MODULE CODE" block; they are inserted at module level in the
   same file, just before the code that uses them. Do not use names that are not defined or imported.
5. No new third-party dependencies. Do not change any other function and do not touch the tests.

## Output format
Reply with exactly these two sections and nothing else before them:

### NEW MODULE CODE
```python
# new classes / functions / constants / imports needed by the new version (or just "# none")
```

### NEW FUNCTION
```python
# the complete new version of get_clean_message_list, with its decorators
```

After the two sections, give at most 3 short bullet points on what you changed.


===== assistant =====

### NEW MODULE CODE
```python
from typing import Protocol


class _MessageConversionStrategy(Protocol):
    def encode_images(self, content: list, flatten_messages_as_text: bool) -> None: ...

    def initial_content(self, content: Any) -> Any: ...

    def merge_content(self, previous_content: Any, content: list) -> None: ...


class _ImageEncodingStrategy:
    def encode_images(self, content: list, flatten_messages_as_text: bool) -> None:
        for element in content:
            assert isinstance(element, dict), "Error: this element should be a dict:" + str(element)
            if element["type"] == "image":
                assert not flatten_messages_as_text, f"Cannot use images with {flatten_messages_as_text=}"
                element["image"] = encode_image_base64(element["image"])

    def initial_content(self, content: Any) -> Any:
        return content

    def merge_content(self, previous_content: Any, content: list) -> None:
        for el in content:
            if el["type"] == "text" and previous_content[-1]["type"] == "text":
                previous_content[-1]["text"] += "\n" + el["text"]
            else:
                previous_content.append(el)


class _ImageURLConversionStrategy:
    def encode_images(self, content: list, flatten_messages_as_text: bool) -> None:
        for element in content:
            assert isinstance(element, dict), "Error: this element should be a dict:" + str(element)
            if element["type"] == "image":
                assert not flatten_messages_as_text, f"Cannot use images with {flatten_messages_as_text=}"
                element.update(
                    {
                        "type": "image_url",
                        "image_url": {"url": make_image_url(encode_image_base64(element.pop("image")))},
                    }
                )

    def initial_content(self, content: Any) -> Any:
        return content

    def merge_content(self, previous_content: Any, content: list) -> None:
        for el in content:
            if el["type"] == "text" and previous_content[-1]["type"] == "text":
                previous_content[-1]["text"] += "\n" + el["text"]
            else:
                previous_content.append(el)


class _FlattenedTextStrategy:
    def encode_images(self, content: list, flatten_messages_as_text: bool) -> None:
        for element in content:
            assert isinstance(element, dict), "Error: this element should be a dict:" + str(element)
            if element["type"] == "image":
                assert not flatten_messages_as_text, f"Cannot use images with {flatten_messages_as_text=}"

    def initial_content(self, content: Any) -> Any:
        return content[0]["text"]

    def merge_content(self, previous_content: Any, content: list) -> None:
        previous_content += "\n" + content[0]["text"]
```

### NEW FUNCTION
```python
def get_clean_message_list(
    message_list: list[ChatMessage | dict],
    role_conversions: dict[MessageRole, MessageRole] | dict[str, str] = {},
    convert_images_to_image_urls: bool = False,
    flatten_messages_as_text: bool = False,
) -> list[dict[str, Any]]:
    """
    Creates a list of messages to give as input to the LLM. These messages are dictionaries and chat template compatible with transformers LLM chat template.
    Subsequent messages with the same role will be concatenated to a single message.

    Args:
        message_list (`list[ChatMessage | dict]`): List of chat messages. Mixed types are allowed.
        role_conversions (`dict[MessageRole, MessageRole]`, *optional* ): Mapping to convert roles.
        convert_images_to_image_urls (`bool`, default `False`): Whether to convert images to image URLs.
        flatten_messages_as_text (`bool`, default `False`): Whether to flatten messages as text.
    """
    if flatten_messages_as_text:
        strategy = _FlattenedTextStrategy()
    elif convert_images_to_image_urls:
        strategy = _ImageURLConversionStrategy()
    else:
        strategy = _ImageEncodingStrategy()

    output_message_list: list[dict[str, Any]] = []
    message_list = deepcopy(message_list)  # Avoid modifying the original list
    for message in message_list:
        if isinstance(message, dict):
            message = ChatMessage.from_dict(message)
        role = message.role
        if role not in MessageRole.roles():
            raise ValueError(f"Incorrect role {role}, only {MessageRole.roles()} are supported for now.")

        if role in role_conversions:
            message.role = role_conversions[role]  # type: ignore
        if isinstance(message.content, list):
            strategy.encode_images(message.content, flatten_messages_as_text)

        if len(output_message_list) > 0 and message.role == output_message_list[-1]["role"]:
            assert isinstance(message.content, list), "Error: wrong content:" + str(message.content)
            strategy.merge_content(output_message_list[-1]["content"], message.content)
        else:
            output_message_list.append(
                {
                    "role": message.role,
                    "content": strategy.initial_content(message.content),
                }
            )
    return output_message_list
```

===== user =====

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

===== assistant =====

### NEW MODULE CODE
```python
from typing import Protocol


class _MessageConversionStrategy(Protocol):
    def encode_images(self, content: list, flatten_messages_as_text: bool) -> None: ...

    def initial_content(self, content: Any) -> Any: ...

    def merge_content(self, previous_content: Any, content: list) -> Any: ...


class _ImageEncodingStrategy:
    def encode_images(self, content: list, flatten_messages_as_text: bool) -> None:
        for element in content:
            assert isinstance(element, dict), "Error: this element should be a dict:" + str(element)
            if element["type"] == "image":
                assert not flatten_messages_as_text, f"Cannot use images with {flatten_messages_as_text=}"
                element["image"] = encode_image_base64(element["image"])

    def initial_content(self, content: Any) -> Any:
        return content

    def merge_content(self, previous_content: Any, content: list) -> Any:
        for el in content:
            if el["type"] == "text" and previous_content[-1]["type"] == "text":
                previous_content[-1]["text"] += "\n" + el["text"]
            else:
                previous_content.append(el)
        return previous_content


class _ImageURLConversionStrategy:
    def encode_images(self, content: list, flatten_messages_as_text: bool) -> None:
        for element in content:
            assert isinstance(element, dict), "Error: this element should be a dict:" + str(element)
            if element["type"] == "image":
                assert not flatten_messages_as_text, f"Cannot use images with {flatten_messages_as_text=}"
                element.update(
                    {
                        "type": "image_url",
                        "image_url": {"url": make_image_url(encode_image_base64(element.pop("image")))},
                    }
                )

    def initial_content(self, content: Any) -> Any:
        return content

    def merge_content(self, previous_content: Any, content: list) -> Any:
        for el in content:
            if el["type"] == "text" and previous_content[-1]["type"] == "text":
                previous_content[-1]["text"] += "\n" + el["text"]
            else:
                previous_content.append(el)
        return previous_content


class _FlattenedTextStrategy:
    def encode_images(self, content: list, flatten_messages_as_text: bool) -> None:
        for element in content:
            assert isinstance(element, dict), "Error: this element should be a dict:" + str(element)
            if element["type"] == "image":
                assert not flatten_messages_as_text, f"Cannot use images with {flatten_messages_as_text=}"

    def initial_content(self, content: Any) -> Any:
        return content[0]["text"]

    def merge_content(self, previous_content: Any, content: list) -> Any:
        return previous_content + "\n" + content[0]["text"]
```

### NEW FUNCTION
```python
def get_clean_message_list(
    message_list: list[ChatMessage | dict],
    role_conversions: dict[MessageRole, MessageRole] | dict[str, str] = {},
    convert_images_to_image_urls: bool = False,
    flatten_messages_as_text: bool = False,
) -> list[dict[str, Any]]:
    """
    Creates a list of messages to give as input to the LLM. These messages are dictionaries and chat template compatible with transformers LLM chat template.
    Subsequent messages with the same role will be concatenated to a single message.

    Args:
        message_list (`list[ChatMessage | dict]`): List of chat messages. Mixed types are allowed.
        role_conversions (`dict[MessageRole, MessageRole]`, *optional* ): Mapping to convert roles.
        convert_images_to_image_urls (`bool`, default `False`): Whether to convert images to image URLs.
        flatten_messages_as_text (`bool`, default `False`): Whether to flatten messages as text.
    """
    if flatten_messages_as_text:
        strategy: _MessageConversionStrategy = _FlattenedTextStrategy()
    elif convert_images_to_image_urls:
        strategy = _ImageURLConversionStrategy()
    else:
        strategy = _ImageEncodingStrategy()

    output_message_list: list[dict[str, Any]] = []
    message_list = deepcopy(message_list)  # Avoid modifying the original list
    for message in message_list:
        if isinstance(message, dict):
            message = ChatMessage.from_dict(message)
        role = message.role
        if role not in MessageRole.roles():
            raise ValueError(f"Incorrect role {role}, only {MessageRole.roles()} are supported for now.")

        if role in role_conversions:
            message.role = role_conversions[role]  # type: ignore
        if isinstance(message.content, list):
            strategy.encode_images(message.content, flatten_messages_as_text)

        if len(output_message_list) > 0 and message.role == output_message_list[-1]["role"]:
            assert isinstance(message.content, list), "Error: wrong content:" + str(message.content)
            output_message_list[-1]["content"] = strategy.merge_content(
                output_message_list[-1]["content"], message.content
            )
        else:
            output_message_list.append(
                {
                    "role": message.role,
                    "content": strategy.initial_content(message.content),
                }
            )
    return output_message_list
```