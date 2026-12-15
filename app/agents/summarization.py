

def summarize_conversation(llm_client, existing_summary, messages) -> str:

    formatted_messages= "\n".join(
        f"{message.type}: {message.content}"
        for message in messages
    )

    summary_prompt = f"""
     Update the conversation summary using the existing summary and new messages.
     
     Instructions:
     - Preserve relevant user preferences,facts, decisions and unresolved topics
     - Incorporate new information from messages
     - Retain important information from from existing summary unless it is outdated
     - Do not invent information or make assumptions 
     - Return only the updated summary
     
     Existing summary:
     {existing_summary or "No existing summary"}
     
     Messages:
     {formatted_messages}
    """

    return llm_client.invoke(summary_prompt)

def should_summarize(messages, chat_model, threshold: int) -> bool:
    token_counts = chat_model.get_num_tokens_from_messages(messages)
    return token_counts > threshold


