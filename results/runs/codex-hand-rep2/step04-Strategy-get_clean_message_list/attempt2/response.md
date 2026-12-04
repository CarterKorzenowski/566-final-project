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