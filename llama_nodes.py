# This is free and unencumbered software released into the public domain.
#
# Anyone is free to copy, modify, publish, use, compile, sell, or distribute
# this software, either in source code form or as a compiled binary, for any
# purpose, commercial or non-commercial, and by any means.
#
# In jurisdictions that recognize copyright laws, the author or authors of this
# software dedicate any and all copyright interest in the software to the public
# domain. We make this dedication for the benefit of the public at large and to
# the detriment of our heirs and successors. We intend this dedication to be an
# overt act of relinquishment in perpetuity of all present and future rights to
# this software under copyright law.
#
# THE SOFTWARE IS PROVIDED “AS IS”, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN
# ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
# WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

import base64
import io
import os

import folder_paths
import llama_cpp
import numpy as np
from PIL import Image

from . import util

MODELS_DIR = os.path.join(folder_paths.models_dir, "llamacpp")
folder_paths.add_model_folder_path("llamacpp", MODELS_DIR)

SPLIT_MODES = {
    "LLAMA_SPLIT_MODE_NONE": llama_cpp.LLAMA_SPLIT_MODE_NONE,
    "LLAMA_SPLIT_MODE_LAYER": llama_cpp.LLAMA_SPLIT_MODE_LAYER,
    "LLAMA_SPLIT_MODE_ROW": llama_cpp.LLAMA_SPLIT_MODE_ROW
}

def image_to_url(image):
    """
    Convert an image to a data: URL for llama.cpp.
    """
    if image.dim() == 4:
        image = image[0]
    image = image.to("cpu")
    image = image.clamp(0, 1).numpy()
    image = (image * 255).astype(np.uint8)
    image = Image.fromarray(image, mode="RGB")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    image = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{image}"

class YALlamaLoadModel:
    """
    Load a llama.cpp model.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model_path": (folder_paths.get_filename_list("llamacpp"),),
                "seed": ("INT", {"default": -1, "min": -1, "max": 0x7fffffffffffffff}),
                "n_gpu_layers": ("INT", {"default": -1, "min": -1, "max": 0x10000}),
                "split_mode": (list(SPLIT_MODES.keys()),),
                "main_gpu": ("INT", {"default": 0, "min": 0, "max": 0x100}),
                "n_ctx": ("INT", {"default": 0, "min": 0, "max": 0x1000000}),
                "kwargs": ("STRING",),
            }
        }

    RETURN_TYPES = ("LLAMACPP_MODEL",)
    FUNCTION = "load"

    CATEGORY = "yallama"

    def load(self, model_path, seed, split_mode, n_ctx, **kwargs):
        kwargs = util.mkkwargs(kwargs)
        if seed >= 0:
            kwargs["seed"] = seed
        llm = llama_cpp.Llama(
            model_path=os.path.join(MODELS_DIR, model_path),
            split_mode=SPLIT_MODES[split_mode],
            n_ctx=n_ctx,
            **kwargs
        )
        return (llm,)

class YALlamaCreateConversation:
    """
    Create or append to a llama.cpp conversation.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "role": ("STRING", {"default": "user"}),
                "text": ("STRING", {"multiline": True}),
            },
            "optional": {
                "previous": ("LLAMACPP_CONVERSATION",),
                "image": ("IMAGE",),
            },
        }

    RETURN_TYPES = ("LLAMACPP_CONVERSATION",)
    FUNCTION = "make"

    CATEGORY = "yallama"

    def make(self, role, text, image=None, previous=None):
        conv = previous[:] if previous else []
        if not (image is None):
            content = [{
                "type": "image_url",
                "image_url": image_to_url(image)
            }]
            if text != "":
                content.append({
                    "type": "text",
                    "text": text
                })
        else:
            content = text
        conv.append({
            "role": role,
            "content": content
        })
        return (conv,)

class YALlamaUnpackConversation:
    """
    Unpack a part of a llama.cpp conversation.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "conversation": ("LLAMACPP_CONVERSATION",),
                "index": ("INT", {"default": -1, "min": -1024, "max": 1024}),
            }
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("role", "text")
    FUNCTION = "unpack"

    CATEGORY = "yallama"

    def unpack(self, conversation, index):
        part = conversation[index]
        role = None
        text = None

        if isinstance(part, str):
            text = part

        if isinstance(part, dict):
            if "role" in part:
                role = part["role"]

            if "content" in part:
                content = part["content"]
                if isinstance(content, str):
                    text = content

                if isinstance(content, list):
                    for cpart in content:
                        if isinstance(cpart, dict) and "type" in cpart:
                            if cpart["type"] == "text":
                                text = cpart["text"]

        return (role, text)

class YALlamaChatCompletion:
    """
    Generate a llama.cpp chat completion.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": ("LLAMACPP_MODEL",),
                "messages": ("LLAMACPP_CONVERSATION",),
                "seed": ("INT", {"default": -1, "min": -1, "max": 0x7fffffffffffffff}),
                "kwargs": ("STRING",),
            },
            "optional": {
                "grammar": ("LLAMACPP_GRAMMAR",)
            }
        }

    RETURN_TYPES = ("LLAMACPP_CHAT_COMPLETION", "LLAMACPP_CONVERSATION")
    FUNCTION = "generate"

    CATEGORY = "yallama"

    def generate(self, model, messages, seed, grammar=None, **kwargs):
        kwargs = util.mkkwargs(kwargs)
        if seed >= 0:
            kwargs["seed"] = seed
        res = model.create_chat_completion(
            messages,
            grammar=grammar,
            **kwargs
        )
        return (res, messages + [res["choices"][0]["message"]])

class YALlamaGrammar:
    """
    Create a llama.cpp grammar.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "grammar": ("STRING", {"multiline": True}),
                "json": ([False, True],)
            }
        }

    RETURN_TYPES = ("LLAMACPP_GRAMMAR",)
    FUNCTION = "make"

    CATEGORY = "yallama"

    def make(self, grammar, json):
        if json:
            res = llama_cpp.LlamaGrammar.from_json_schema(grammar)
        else:
            res = llama_cpp.LlamaGrammar.from_string(grammar)
        return (res,)
