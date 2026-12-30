from rest_framework import serializers


class ChatRequestSerializer(serializers.Serializer):
    session_id = serializers.UUIDField()
    message = serializers.CharField(allow_blank=False, trim_whitespace=True)


class SessionSerializer(serializers.Serializer):
    session_id = serializers.UUIDField()
