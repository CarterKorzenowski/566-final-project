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