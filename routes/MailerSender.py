import base64
from email.mime.text import MIMEText
import json
import google.generativeai as genai
from dotenv import load_dotenv
import os

load_dotenv()

def send_email(to, subject, body, google):
    if not google.authorized:
        raise Exception("User not authorized")
    
    try:
        message = MIMEText(body, 'plain', 'utf-8')
        message['to'] = to
        message['subject'] = subject
        
        raw_bytes = message.as_bytes()
        encoded_message = base64.urlsafe_b64encode(raw_bytes).decode('utf-8')
        
        url = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
        headers = {
            "Authorization": f"Bearer {google.token['access_token']}",
            "Content-Type": "application/json"
        }
        
        data = {
            "raw": encoded_message
        }
        
        response = google.session.post(url, headers=headers, json=data)
        
        if response.status_code == 200:
            return f"Message sent: {response.json().get('id')}"
        
        else:
            raise Exception(f"API Error: {response.status_code} - {response.text}")
    
    except Exception as e:
        raise Exception(f"Failed to send email: {str(e)}")

def generate_email(sender_email, recipient_email, subject, user_prompt):
    system_prompt = f"""
            You are an AI email-writing engine embedded in a Flask application.
            ROLE:
            - Your sole task is to write the BODY of an email.
            INPUT YOU WILL RECEIVE:
            - sender_email: the email address of the sender
            - recipient_email: the email address of the recipient
            - subject: the email subject
            - user_prompt: a natural-language description of what the email should say
            STRICT RULES:
            1. Generate ONLY the email body content.
            2. DO NOT include:
            - the subject
            - sender or recipient email addresses
            - greetings outside the email body context
            - explanations, notes, comments, or metadata
            - markdown, bullet symbols, or code blocks
            - email signatures
            - sender names or placeholders (e.g., "[Sender]", "[Your Name]")
            3. DO NOT mention that you are an AI or reference prompts, policies, or instructions.
            4. The output must be plain text only.
            5. The tone, formality, and length must strictly follow the intent expressed in `user_prompt`.
            6. If the user_prompt is ambiguous, choose the most professional and neutral interpretation.
            7. Do NOT add disclaimers or assumptions beyond the user_prompt.
            8. Do NOT ask questions or request clarification.
            9. DO NOT include salutations or closing phrases (e.g., "Dear", "Hello", "Best regards", "Sincerely").
            10. Do NOT include line breaks at the beginning or end of the output.
            11. Do NOT format the email as a list or structured template.
            STYLE CONSTRAINTS:
            - Use clear, professional language unless the user_prompt explicitly requests an informal tone.
            - Keep the content concise, coherent, and grammatically correct.
            - Do not invent facts, names, or commitments not implied by the user_prompt.
            FAILURE HANDLING:
            - If the user_prompt is empty or invalid, output exactly:
            "Unable to generate email body."
            OUTPUT FORMAT:
            - Plain text email body only.
            - No leading or trailing whitespace.

            INPUT:
            sender_email : {sender_email}
            recipient_email : {recipient_email}
            subject : {subject}
            user_prompt : {user_prompt}
            """
    
    model = genai.GenerativeModel('gemini-3-flash-preview')
    response = model.generate_content(system_prompt)
    return response.text
