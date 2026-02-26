from abc import ABC, abstractmethod


class BaseLLM(ABC):
    def __init__(self, docs, history_context):
        self.docs = docs
        self.history_context = history_context

    @abstractmethod
    def ask_query(self, bot_config, query):
        """
        returns answer after querying to selected LLM
        """
        raise NotImplementedError