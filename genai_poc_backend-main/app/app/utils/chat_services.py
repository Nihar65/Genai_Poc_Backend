import logging
import os


from app.core.agent_pool_config import agent_settings
from app.core.config import settings
from app.utils.llm_instance import get_instance_answer

_logger = logging.getLogger(__name__)


class Chat:

    # def format_assistant_content(self,content):
    #     if isinstance(content, dict):
    #         answer = content.get("answer", "")
    #         suggestions = content.get("suggested_questions", [])
    #         if suggestions:
    #             suggestion_str = "\nSuggested questions:\n" + "\n".join(f"- {q}" for q in suggestions)
    #         else:
    #             suggestion_str = ""
    #         return answer.strip() + "\n" + suggestion_str
    #     return str(content)
    #
    # def format_chat_history(self, history):
    #     formatted_messages = []
    #
    #     for message in history:
    #         role = message.get("role", "").capitalize()
    #         content = message.get("content", "")
    #
    #         if role == "Assistant":
    #             content = self.format_assistant_content(content)
    #
    #         formatted_messages.append(f"{role}: {content.strip()}")
    #
    #     return "\n".join(formatted_messages), formatted_messages


    def create_chat_summary(self, chat_history, chat_summary, user_id, company_id):
        """
            Generates a concise summary of a user's chat history using an LLM,
            then saves it to a file under the company's directory.

            Args:
                chat_history (list): List of previous chat exchanges.
                Chat_summary (str): Existing summary or hints.
                User_id (str/int): Identifier for the user.
                Company_id (str/int): Identifier for the company.

            Returns:
                str: The generated summary or error message.
        """
        prompt = """
            In case when history is none responce should be empty string
                       You are an expert in user profiling and chat summarization. Your task is to generate a concise, high-signal summary of the user's conversation history using both the recent chat ({chat_history}) and a previously stored summary ({chat_summary}).
                       
                Your goal is to:
                Merge insights from both sources, giving slightly higher weight to recent interactions while retaining relevant context from the prior summary.
                Identify the user's core intent, recurring interests, and commonly discussed domains or topics.
                Highlight behavioral patterns such as repeated focus areas, question types (e.g., recommendations, plot analysis), or thematic preferences (e.g., genres, formats).
                Preserve past context unless clearly outdated, and blend old and new interests into a unified summary.
                Instructions:
              Do not include headers, formatting, or explanatory text.
              Do not generate code or wrap the response in markdown.
              Return only the summary as a single, clean paragraph.
              If there is no meaningful data, return an empty string.
                Prioritize chat_history in case of conflict but retain meaningful insights from chat_summary.
                Do not include generic observations like "no other topics discussed."
                Avoid meta-responses such as “Here is a summary...” or “Based on the chat...”
                Return only the final summary as a single clean paragraph — no headings, formatting, or explanatory text.
                Be concise but meaningful. Reflect real interests and patterns that support tagging, personalization, and future contextual recall.
                If there’s insufficient data to build a meaningful profile, return an empty string.
                Don't give markdown if response is empty.  
        """

        _logger.debug(f"Generating chat summary for user_id={user_id}, company_id={company_id}")
        answer, cb = get_instance_answer(
            pool_instance=agent_settings.CHAT_SUMMARY.get('pool_handler'),
            llm_config={'system_prompt_template': agent_settings.CHAT_SUMMARY.get("prompt"),
            # llm_config={'system_prompt_template': prompt,
                        ' temperature': agent_settings.CHAT_SUMMARY.get('temperature', 0.0)},
            similar_docs="",
            history=[],
            params={"chat_summary":chat_summary,
                    "chat_history":chat_history
                    }

        )
        _logger.info("Summary generated successfully by LLM.")
        base_data_directory = os.path.join(settings.BASE_DATA_DIR, f'chat_summary/{company_id}')
        if not os.path.exists(base_data_directory):
            os.makedirs(base_data_directory)
        file_path = os.path.join(base_data_directory, f"{user_id}.txt")
        with open(file_path, "w") as f:
            f.write(answer)

        _logger.info(f"Summary file created successfully at {file_path}")


    def get_chat_summary(self,user_id, company_id):
        """
            Retrieves a previously saved chat summary for a given user and company.

            Args:
                user_id (str/int): The user identifier.
                Company_id (str/int): The company identifier.

            Returns:
                str: The chat summary if the file exists, otherwise an empty string.
        """
        file_path = os.path.join(settings.BASE_DATA_DIR, f'chat_summary/{company_id}', f"{user_id}.txt")
        _logger.debug(f"Looking for summary file at: {file_path}")

        if not os.path.exists(file_path):
            _logger.info(f"Summary file not found for user_id={user_id}, company_id={company_id}")
            return ""
        with open(file_path, "r") as f:
            summary = f.read()
        _logger.info(f"Successfully retrieved summary for user_id={user_id}, company_id={company_id}")
        return summary


chat_obj = Chat()