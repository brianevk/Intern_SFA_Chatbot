import 'package:flutter/material.dart';
import '../../data/models/chat_message_model.dart';
import 'user_message_bubble.dart';
import 'ai_text_bubble.dart';
import 'ai_response_group.dart';
import 'streaming_message_bubble.dart';

class MessageRenderer extends StatelessWidget {
  final ChatMessageModel message;

  const MessageRenderer({super.key, required this.message});

  @override
  Widget build(BuildContext context) {
    if (message.isUser) {
      return Align(
        alignment: Alignment.centerRight,
        child: UserMessageBubble(message: message),
      );
    }

    if (message.isError) {
      return Align(
        alignment: Alignment.centerLeft,
        child: AiTextBubble(text: message.text, isError: true),
      );
    }

    if (message.isStreaming) {
      return Align(
        alignment: Alignment.centerLeft,
        child: StreamingMessageBubble(message: message),
      );
    }

    // AI response: group answer text + optional table card + actions
    return Align(
      alignment: Alignment.centerLeft,
      child: AiResponseGroup(message: message),
    );
  }
}
