# This is just a basic started project planned to potentially grow depending in my needs

import tempfile
from pdf2image import convert_from_path
from pathlib import Path
import base64
import os
from openai import OpenAI
from pprint import pformat
import easyocr
import sys
import re
from typing import List

# Poppler needs to be accessible in the path, here is an example when used with gitbash on Windows:
# export PATH=/d/Programs/poppler-24.08.0/Library/bin/:$PATH

def local_ocr_image(image_path: str):
    reader = easyocr.Reader(['en'])
    ocred_text: str = reader.readtext(str(image_path))
    for text in ocred_text:
        ocred_text += (f'OCRed text: {text}\n')

def llm_ocr_image(image_path: str, image_file_type: str, model_name: str =  "gemma3-27b") -> str:
    prompt_image_to_text: str = """
To ensure accurate and high-quality output, follow these guidelines when transforming text from the document into Markdown (MD) format:
1. Output Format
  * Accurately convert text from the document into MD format, preserving all original content and structure.
  * Do not use triple backticks (```) to avoid code block formatting.
  * Do not comment on the overall document.
  * Maintain all original formatting, including:
    * Headings (e.g., # Heading 1, ## Heading 2)
    * Font styles (e.g., bold, italic, underline)
    * Font sizes
2. Image Handling
  * If the document contains images, provide a detailed description of each image for technical documentation purposes.
  * Include relevant information such as:
    * Data paths and storage locations
    * System architecture and component interactions
    * Dependencies between components and how they relate to each other
3. Section Tags
  * If the document begins with a header section, enclose it with <HEADER> and </HEADER> tags. If you are unsure, do not add   these tags.
  * If the document ends with a footer section, enclose it with <FOOTER> and </FOOTER> tags. If you are unsure, do not add   these tags.
"""
    
    content: str = ""
    with open(image_path, "rb") as f:
        base64_encoded_image: str = base64.b64encode(f.read()).decode('ascii')
        message_to_llm: list = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt_image_to_text},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/{image_file_type};base64,{base64_encoded_image}"
                        },
                    },
                ],
            }
        ]
        print(f"model: >{model_name}<\nmessage_to_llm={str(pformat(message_to_llm))[:300]}...")

        response = client.chat.completions.create(
            model=model_name,
            messages=message_to_llm,
        )

        sub_content: str = response.choices[0].message.content
        #print(f"sub_content={sub_content}")
        content += sub_content + "\n"
    return content


def correct_titles(content: str) -> str:
    contents: List = []
    print("In correct_titles")
    for line in content.split("\n"):
        match = re.search(re.compile(r'^\s*[#]*\s*(?P<chapter>(\d+(\.\d+)*))\s+'), line)
        if match:
            chapter_deepness: int = len(str(match.group('chapter')).split('.'))
            print(f"Tranforming {line} to:")
            line = "\n" + re.sub(r'^\s*[#]+', '#' * chapter_deepness, line) + "\n"
            print(f"{line}")
        contents.append(line)
    return '\n'.join(contents)

def _pdf_to_image(pdf_path: str, image_file_type: str):
    path: str = tempfile.mkdtemp(prefix="tmpimg")
    images_from_path = convert_from_path(pdf_path, output_folder=path, fmt=image_file_type, grayscale=True, dpi=300)
    print(f"Stored images in {path}")
    return path

def pdf_to_md(pdf_path: str, image_file_type: str, max_pages: int = -1) -> None:
    print(f"Transforming {pdf_path} into multiple {image_file_type} files.")
    path=_pdf_to_image(pdf_path, image_file_type) 
    content: str = ""
    for index, image_path in enumerate(list(Path(path).rglob("*"))): #f"*.{image_file_type}")):
        if max_pages >= 0 and index > max_pages: break
        print(f"OCRing page {index + 1}")
        content += f'<-- Page {index + 1} -->\n{llm_ocr_image(image_path, "png")}\n'
    content = correct_titles(content)
    out_file_name: str = pdf_path+".md"
    with open(out_file_name, "w", encoding="utf-8") as file:
        file.write(content)
    print(f"OCRed file into {out_file_name}")
    # Cleanup with:  
    # rm -rf $HOME/AppData/Local/Temp/tmpimg*

client = OpenAI(
    base_url=os.getenv("OPENAI_BASE_URL"),
    # base_url="https://api.openai.com/v1"
    # api_key=os.getenv("OPENAI_API_KEY") is default
)

pdf_path: str = sys.argv[1]
image_file_type: str = sys.argv[2] if len(sys.argv) > 2 else "png"

pdf_to_md(pdf_path, image_file_type)