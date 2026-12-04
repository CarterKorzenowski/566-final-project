===== user =====

## Role
You are refactoring `smolagents` (Hugging Face's agent framework, Python 3.10+). This is a behavior-preserving
refactoring: the code must get simpler, and everything it does must stay exactly the same.

## Task
Apply the **Strategy** pattern to `get_clean_message_list` in `src/smolagents/models.py`
(cyclomatic complexity 16, cognitive complexity 45, 52 lines).
Why this target was chosen: Its image and text transformations vary with conversion settings, making those selectable behaviors candidates for separate strategies.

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
src/smolagents/models.py:523: messages_as_dicts = get_clean_message_list(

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
    def encode_image(self, element: dict[str, Any]) -> None: ...

    def get_content(self, message: ChatMessage) -> Any: ...

    def append_content(self, output_message: dict[str, Any], message: ChatMessage) -> None: ...


class _ImageURLStrategy:
    def encode_image(self, element: dict[str, Any]) -> None:
        element.update(
            {
                "type": "image_url",
                "image_url": {"url": make_image_url(encode_image_base64(element.pop("image")))},
            }
        )

    def get_content(self, message: ChatMessage) -> Any:
        return message.content

    def append_content(self, output_message: dict[str, Any], message: ChatMessage) -> None:
        for el in message.content:
            if el["type"] == "text" and output_message["content"][-1]["type"] == "text":
                # Merge consecutive text messages rather than creating new ones
                output_message["content"][-1]["text"] += "\n" + el["text"]
            else:
                output_message["content"].append(el)


class _EncodedImageStrategy:
    def encode_image(self, element: dict[str, Any]) -> None:
        element["image"] = encode_image_base64(element["image"])

    def get_content(self, message: ChatMessage) -> Any:
        return message.content

    def append_content(self, output_message: dict[str, Any], message: ChatMessage) -> None:
        for el in message.content:
            if el["type"] == "text" and output_message["content"][-1]["type"] == "text":
                # Merge consecutive text messages rather than creating new ones
                output_message["content"][-1]["text"] += "\n" + el["text"]
            else:
                output_message["content"].append(el)


class _FlattenedTextStrategy:
    def encode_image(self, element: dict[str, Any]) -> None:
        raise AssertionError("flattened text cannot encode images")

    def get_content(self, message: ChatMessage) -> Any:
        return message.content[0]["text"]

    def append_content(self, output_message: dict[str, Any], message: ChatMessage) -> None:
        output_message["content"] += "\n" + message.content[0]["text"]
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
    output_message_list: list[dict[str, Any]] = []
    message_list = deepcopy(message_list)  # Avoid modifying the original list
    strategy: _MessageConversionStrategy = (
        _FlattenedTextStrategy()
        if flatten_messages_as_text
        else _ImageURLStrategy()
        if convert_images_to_image_urls
        else _EncodedImageStrategy()
    )

    for message in message_list:
        if isinstance(message, dict):
            message = ChatMessage.from_dict(message)
        role = message.role
        if role not in MessageRole.roles():
            raise ValueError(f"Incorrect role {role}, only {MessageRole.roles()} are supported for now.")

        if role in role_conversions:
            message.role = role_conversions[role]  # type: ignore
        if isinstance(message.content, list):
            for element in message.content:
                assert isinstance(element, dict), "Error: this element should be a dict:" + str(element)
                if element["type"] == "image":
                    assert not flatten_messages_as_text, f"Cannot use images with {flatten_messages_as_text=}"
                    if not flatten_messages_as_text:
                        strategy.encode_image(element)

        if len(output_message_list) > 0 and message.role == output_message_list[-1]["role"]:
            assert isinstance(message.content, list), "Error: wrong content:" + str(message.content)
            strategy.append_content(output_message_list[-1], message)
        else:
            output_message_list.append(
                {
                    "role": message.role,
                    "content": strategy.get_content(message),
                }
            )
    return output_message_list
```

- Added strategies for image URL conversion, image encoding, and flattened text.
- Delegated content conversion and merging to the selected strategy.