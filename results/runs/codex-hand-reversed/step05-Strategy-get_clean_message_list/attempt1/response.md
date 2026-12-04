### NEW MODULE CODE
```python
class _MessageConversionStrategy:
    def encode_image(self, element: dict[str, Any]) -> None:
        raise NotImplementedError

    def get_content(self, content: Any) -> Any:
        raise NotImplementedError

    def merge_content(self, output_content: Any, message_content: Any) -> None:
        raise NotImplementedError


class _ImageUrlStrategy(_MessageConversionStrategy):
    def encode_image(self, element: dict[str, Any]) -> None:
        element.update(
            {
                "type": "image_url",
                "image_url": {"url": make_image_url(encode_image_base64(element.pop("image")))},
            }
        )

    def get_content(self, content: Any) -> Any:
        return content

    def merge_content(self, output_content: Any, message_content: Any) -> None:
        for el in message_content:
            if el["type"] == "text" and output_content[-1]["type"] == "text":
                # Merge consecutive text messages rather than creating new ones
                output_content[-1]["text"] += "\n" + el["text"]
            else:
                output_content.append(el)


class _EncodedImageStrategy(_MessageConversionStrategy):
    def encode_image(self, element: dict[str, Any]) -> None:
        element["image"] = encode_image_base64(element["image"])

    def get_content(self, content: Any) -> Any:
        return content

    def merge_content(self, output_content: Any, message_content: Any) -> None:
        for el in message_content:
            if el["type"] == "text" and output_content[-1]["type"] == "text":
                # Merge consecutive text messages rather than creating new ones
                output_content[-1]["text"] += "\n" + el["text"]
            else:
                output_content.append(el)


class _FlattenedMessageStrategy(_MessageConversionStrategy):
    def encode_image(self, element: dict[str, Any]) -> None:
        assert False, "Cannot use images with flatten_messages_as_text=True"

    def get_content(self, content: Any) -> Any:
        return content[0]["text"]

    def merge_content(self, output_content: Any, message_content: Any) -> None:
        output_content += "\n" + message_content[0]["text"]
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
    strategy: _MessageConversionStrategy
    if flatten_messages_as_text:
        strategy = _FlattenedMessageStrategy()
    elif convert_images_to_image_urls:
        strategy = _ImageUrlStrategy()
    else:
        strategy = _EncodedImageStrategy()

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
                    if flatten_messages_as_text:
                        assert not flatten_messages_as_text, f"Cannot use images with {flatten_messages_as_text=}"
                    else:
                        strategy.encode_image(element)

        if len(output_message_list) > 0 and message.role == output_message_list[-1]["role"]:
            assert isinstance(message.content, list), "Error: wrong content:" + str(message.content)
            if flatten_messages_as_text:
                output_message_list[-1]["content"] += "\n" + message.content[0]["text"]
            else:
                strategy.merge_content(output_message_list[-1]["content"], message.content)
        else:
            output_message_list.append(
                {
                    "role": message.role,
                    "content": strategy.get_content(message.content),
                }
            )
    return output_message_list
```

- Added conversion strategies for flattened content, encoded images, and image URLs.
- Selected one strategy based on the existing options and delegated image encoding and content handling.
- Kept the function signature and role handling unchanged.