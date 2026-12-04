### NEW MODULE CODE
```python
class _MessageConversionStrategy:
    def encode_images(self, content: list, flatten_messages_as_text: bool) -> None:
        for element in content:
            assert isinstance(element, dict), "Error: this element should be a dict:" + str(element)
            if element["type"] == "image":
                assert not flatten_messages_as_text, f"Cannot use images with {flatten_messages_as_text=}"
                self.encode_image(element)

    def encode_image(self, element: dict) -> None:
        raise NotImplementedError

    def merge_content(self, output_content: Any, content: list) -> None:
        raise NotImplementedError

    def new_content(self, content: Any) -> Any:
        raise NotImplementedError


class _ImageUrlMessageStrategy(_MessageConversionStrategy):
    def encode_image(self, element: dict) -> None:
        element.update(
            {
                "type": "image_url",
                "image_url": {"url": make_image_url(encode_image_base64(element.pop("image")))},
            }
        )

    def merge_content(self, output_content: Any, content: list) -> None:
        for el in content:
            if el["type"] == "text" and output_content[-1]["type"] == "text":
                # Merge consecutive text messages rather than creating new ones
                output_content[-1]["text"] += "\n" + el["text"]
            else:
                output_content.append(el)

    def new_content(self, content: Any) -> Any:
        return content


class _EncodedImageMessageStrategy(_MessageConversionStrategy):
    def encode_image(self, element: dict) -> None:
        element["image"] = encode_image_base64(element["image"])

    def merge_content(self, output_content: Any, content: list) -> None:
        for el in content:
            if el["type"] == "text" and output_content[-1]["type"] == "text":
                # Merge consecutive text messages rather than creating new ones
                output_content[-1]["text"] += "\n" + el["text"]
            else:
                output_content.append(el)

    def new_content(self, content: Any) -> Any:
        return content


class _FlattenedMessageStrategy(_MessageConversionStrategy):
    def encode_image(self, element: dict) -> None:
        raise NotImplementedError

    def merge_content(self, output_content: Any, content: list) -> None:
        output_content += "\n" + content[0]["text"]

    def new_content(self, content: Any) -> Any:
        return content[0]["text"]


def _select_message_conversion_strategy(
    convert_images_to_image_urls: bool, flatten_messages_as_text: bool
) -> _MessageConversionStrategy:
    if flatten_messages_as_text:
        return _FlattenedMessageStrategy()
    if convert_images_to_image_urls:
        return _ImageUrlMessageStrategy()
    return _EncodedImageMessageStrategy()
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
    strategy = _select_message_conversion_strategy(convert_images_to_image_urls, flatten_messages_as_text)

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
                    "content": strategy.new_content(message.content),
                }
            )
    return output_message_list
```

- Added conversion strategies for image URL conversion, image encoding, and text flattening.
- Selected a strategy once, then delegated image conversion and content merging to it.