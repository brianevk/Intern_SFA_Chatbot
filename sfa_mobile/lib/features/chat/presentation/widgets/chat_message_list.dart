import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../data/models/chat_message_model.dart';
import '../providers/chat_provider.dart';
import 'chat_welcome_panel.dart';
import 'message_renderer.dart';
import 'loading_message.dart';

class ChatMessageList extends ConsumerStatefulWidget {
  const ChatMessageList({super.key});

  @override
  ConsumerState<ChatMessageList> createState() => _ChatMessageListState();
}

class _ChatMessageListState extends ConsumerState<ChatMessageList> {
  final _scrollController = ScrollController();

  @override
  void dispose() {
    _scrollController.dispose();
    super.dispose();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 300),
          curve: Curves.easeOut,
        );
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final messages = ref.watch(chatMessagesProvider);

    // Scroll to bottom whenever messages change
    ref.listen(chatMessagesProvider, (_, __) => _scrollToBottom());

    return ListView.separated(
      controller: _scrollController,
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.pageHorizontalPadding,
        vertical: AppSpacing.md,
      ),
      itemCount: messages.length + 1, // +1 for welcome panel at the top
      separatorBuilder: (_, __) => const SizedBox(height: AppSpacing.md),
      itemBuilder: (context, index) {
        if (index == 0) return const ChatWelcomePanel();
        final message = messages[index - 1];
        return _buildMessage(message);
      },
    );
  }

  Widget _buildMessage(ChatMessageModel message) {
    if (message.isLoading) return const LoadingMessage();
    return MessageRenderer(message: message);
  }
}
