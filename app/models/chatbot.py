from datetime import datetime, timezone
from mongoengine import (
    Document, StringField, DateTimeField, ReferenceField, ListField
)


class ChatbotConversation(Document):
    meta = {'collection': 'chatbot_conversations', 'indexes': ['business']}

    business = ReferenceField('Business', unique=True, required=True)
    user = ReferenceField('User', required=True)
    mode = StringField(
        choices=['field_collection', 'suggestion'],
        default='field_collection'
    )
    last_category_asked = StringField(max_length=100)
    created_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
    updated_at = DateTimeField(default=lambda: datetime.now(timezone.utc))

    @property
    def messages(self):
        return list(ChatbotMessage.objects(conversation=self).order_by('sent_at'))


class ChatbotMessage(Document):
    meta = {'collection': 'chatbot_messages', 'indexes': ['conversation']}

    conversation = ReferenceField(ChatbotConversation, required=True)
    role = StringField(choices=['user', 'assistant'], required=True)
    content = StringField(required=True)
    fields_updated = ListField()        # list of business field names
    sent_at = DateTimeField(default=lambda: datetime.now(timezone.utc))
