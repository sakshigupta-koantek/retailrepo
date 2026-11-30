import os
import time
import streamlit as st
from databricks.sdk import WorkspaceClient

# -----------------------------------------
# PAGE CONFIGURATION
# -----------------------------------------

st.set_page_config(
    page_title="RetailOps AI",
    page_icon="🛍️",
    layout="wide"
)

# -----------------------------------------
# GENIE CONNECTION
# -----------------------------------------

GENIE_SPACE_ID = os.getenv("GENIE_SPACE_ID")

client = WorkspaceClient()

# -----------------------------------------
# HEADER
# -----------------------------------------

st.title("🛍️ RetailOps AI")
st.subheader("Sales & Inventory Intelligence Assistant")

st.markdown(
    "Ask questions about sales, stores, products, "
    "inventory, and business performance."
)

st.divider()

# -----------------------------------------
# SESSION STATE
# -----------------------------------------

if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = None

if "messages" not in st.session_state:
    st.session_state.messages = []

# -----------------------------------------
# SIDEBAR
# -----------------------------------------

with st.sidebar:

    st.title("RetailOps AI")

    st.markdown("### Suggested questions")

    suggested_questions = [
        "Which store generated the highest revenue?",
        "What are the top 10 products by profit?",
        "Which products are low in stock?",
        "Which products are out of stock?",
        "Which category generated the highest revenue?",
        "Give me an overall business summary."
    ]

    for question in suggested_questions:

        if st.button(question, use_container_width=True):
            st.session_state.selected_question = question

    st.divider()

    if st.button("🗑️ New conversation", use_container_width=True):

        st.session_state.conversation_id = None
        st.session_state.messages = []

        st.rerun()

# -----------------------------------------
# DISPLAY CHAT HISTORY
# -----------------------------------------

for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# -----------------------------------------
# CHAT INPUT
# -----------------------------------------

user_question = st.chat_input(
    "Ask a question about your retail business..."
)

# Handle suggested questions

if "selected_question" in st.session_state:

    user_question = st.session_state.selected_question

    del st.session_state.selected_question

# -----------------------------------------
# PROCESS QUESTION
# -----------------------------------------

if user_question:

    # Display user question

    st.session_state.messages.append(
        {
            "role": "user",
            "content": user_question
        }
    )

    with st.chat_message("user"):
        st.markdown(user_question)

    with st.chat_message("assistant"):

        with st.spinner("Analyzing your retail data..."):

            try:

                # Check Genie configuration

                if not GENIE_SPACE_ID:

                    raise ValueError(
                        "GENIE_SPACE_ID is not configured. "
                        "Please check the app resource configuration."
                    )

                # -----------------------------------------
                # START OR CONTINUE CONVERSATION
                # -----------------------------------------

                if st.session_state.conversation_id is None:

                    initial = client.genie.start_conversation(
                        space_id=GENIE_SPACE_ID,
                        content=user_question
                    )

                    conversation_id = initial.conversation_id
                    message_id = initial.message_id

                    st.session_state.conversation_id = conversation_id

                else:

                    initial = client.genie.create_message(
                        space_id=GENIE_SPACE_ID,
                        conversation_id=st.session_state.conversation_id,
                        content=user_question
                    )

                    conversation_id = st.session_state.conversation_id
                    message_id = initial.message_id

                # -----------------------------------------
                # WAIT FOR GENIE RESPONSE
                # -----------------------------------------

                response = None
                status = None

                for attempt in range(120):

                    response = client.genie.get_message(
                        space_id=GENIE_SPACE_ID,
                        conversation_id=conversation_id,
                        message_id=message_id
                    )

                    status = str(response.status).split(".")[-1]

                    if status == "COMPLETED":
                        break

                    if status in ["FAILED", "CANCELLED"]:
                        break

                    time.sleep(2)

                # -----------------------------------------
                # HANDLE FAILURE
                # -----------------------------------------

                if status == "FAILED":

                    st.error("Genie request failed.")

                    st.write("Status:", status)

                    genie_error = getattr(response, "error", None)

                    if genie_error:

                        st.write("Genie error details:")

                        try:
                            st.json(genie_error.as_dict())
                        except Exception:
                            st.write(str(genie_error))

                    else:

                        st.write("Full response:")

                        try:
                            st.json(response.as_dict())
                        except Exception:
                            st.write(str(response))

                    answer = (
                        "Genie request failed. "
                        "See the error details above."
                    )

                elif status == "CANCELLED":

                    answer = "The Genie request was cancelled."

                    st.warning(answer)

                elif status != "COMPLETED":

                    answer = (
                        "Genie timed out while processing "
                        "the request."
                    )

                    st.warning(answer)

                # -----------------------------------------
                # EXTRACT SUCCESSFUL RESPONSE
                # -----------------------------------------

                else:

                    answer_parts = []

                    if getattr(response, "attachments", None):

                        for attachment in response.attachments:

                            text_attachment = getattr(
                                attachment,
                                "text",
                                None
                            )

                            if text_attachment:

                                content = getattr(
                                    text_attachment,
                                    "content",
                                    None
                                )

                                if content:
                                    answer_parts.append(content)

                    answer = "\n\n".join(answer_parts)

                    if not answer:

                        answer = (
                            "Genie completed the request, "
                            "but no text response was returned."
                        )

                    st.markdown(answer)

                # -----------------------------------------
                # SAVE ASSISTANT RESPONSE
                # -----------------------------------------

                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": answer
                    }
                )

            # -----------------------------------------
            # HANDLE OTHER ERRORS
            # -----------------------------------------

            except Exception as error:

                answer = f"Error: {str(error)}"

                st.error(answer)

                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": answer
                    }
                )