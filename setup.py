from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="real_estate",
    version="0.0.1",
    author="Mohamed AbdElSabour",
    author_email="contact@codenextai.com",
    description="Real Estate Management App Solution for Frappe Framework",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/msabour11/realestate",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
    python_requires=">=3.10",
    install_requires=[
        # Dependencies will be managed by bench
    ],
)
