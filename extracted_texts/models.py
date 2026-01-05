"""
Models for LLM integration and evaluation.
"""

import logging
import os
import random
import sys
import time
from datetime import datetime
from typing import Optional

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from langchain_aws import ChatBedrock
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import AzureChatOpenAI

# Suppress langchain error tracebacks for throttling exceptions
logging.getLogger("langchain_aws").setLevel(logging.CRITICAL)
logging.getLogger("botocore").setLevel(logging.CRITICAL)


class JudgeModels:
    """
    A class to handle different LLM models for evaluation tasks.
    Supports Azure OpenAI (GPT) and AWS Bedrock (Claude) models.
    """

    def __init__(self, model_name: str = "claude", temperature: float = 0.0, max_tokens: int = 32768):
        """
        Initialize a model for evaluation tasks.

        Args:
            model_name: The name of the model to use ("gpt-4o", "gpt-o3-mini", or "claude")
            temperature: Temperature parameter for the model
            max_tokens: Maximum tokens for model responses
        """
        if model_name == "gpt-4o":
            max_tokens = max_tokens if max_tokens <= 4096 else 4096
            self.llm = AzureChatOpenAI(
                azure_deployment="gpt-4o",
                azure_endpoint="",
                openai_api_key="",
                openai_api_version="2024-02-15-preview",
                temperature=temperature,
                max_tokens=max_tokens,
            )
        elif model_name == "gpt-o3-mini":
            self.llm = AzureChatOpenAI(
                azure_deployment="o3-mini",
                azure_endpoint="",
                openai_api_key="",
                openai_api_version="2025-01-01-preview",
                temperature=temperature,
                max_completion_tokens=max_tokens,
            )
        elif model_name == "claude":
            os.environ["AWS_ACCESS_KEY_ID"] = ""
            os.environ["AWS_SECRET_ACCESS_KEY"] = ""
            os.environ["AWS_DEFAULT_REGION"] = ""
            config = Config(read_timeout=1000, connect_timeout=100, retries={"max_attempts": 3})
            self.bedrock_client = boto3.client(service_name="bedrock-runtime", config=config)

            self.llm = ChatBedrock(
                client=self.bedrock_client,
                model_id="us.anthropic.claude-3-7-sonnet-20250219-v1:0",
                # model_id="us.anthropic.claude-sonnet-4-5-20250929-v1:0",
                # model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
                model_kwargs={
                    "max_tokens": max_tokens,
                    "temperature": temperature,
                    "top_p": 0,
                    "stop_sequences": ["\n\nHuman:", "\n\nAssistant:"],
                },
                max_tokens=max_tokens,
            )
        else:
            raise ValueError(f"Unsupported model name: {model_name}. Use 'gpt-4o', 'gpt-o3-mini', or 'claude'.")

    def call_with_backoff(self, messages, max_retries=10):
        """
        Call the LLM with exponential backoff retry logic for throttling exceptions.
        Works for both AWS Bedrock (Claude) and Azure OpenAI (GPT) models.

        Args:
            messages: The messages to send to the LLM
            max_retries: Maximum number of retry attempts (default: 10)

        Returns:
            The LLM response

        Raises:
            Exception: If max retries are exceeded or non-throttling error occurs
        """
        retry_occurred = False
        for attempt in range(max_retries):
            try:
                response = self.llm.invoke(messages)
                if retry_occurred:
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] ✅ Success: LLM call retry successful after {attempt} attempt(s)!", flush=True)
                return response
            except ClientError as e:
                # Handle AWS Bedrock throttlingvd
                if e.response["Error"]["Code"] == "ThrottlingException":
                    retry_occurred = True
                    wait_time = min(max(10, (4**attempt)), 180) + random.uniform(0, 10)
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] [AWS Bedrock] Rate limited. Retry {attempt + 1}/{max_retries}. Waiting {wait_time:.2f}s...", flush=True)
                    time.sleep(wait_time)
                else:
                    raise
            except Exception as e:
                # Handle Azure OpenAI rate limiting and other errors
                error_msg = str(e).lower()
                if "rate" in error_msg or "throttl" in error_msg or "429" in error_msg:
                    retry_occurred = True
                    wait_time = min(max(10, (4**attempt)), 180) + random.uniform(0, 10)
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] [Azure OpenAI] Rate limited. Retry {attempt + 1}/{max_retries}. Waiting {wait_time:.2f}s...", flush=True)
                    time.sleep(wait_time)
                else:
                    raise
        raise Exception("Max retries exceeded")
