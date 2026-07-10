import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../app/theme/app_colors.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../../../shared/widgets/app_icon_button.dart';
import '../providers/chat_provider.dart';
import '../providers/voice_provider.dart';
import '../providers/connectivity_provider.dart';
import '../../../../core/services/connectivity_service.dart';

class ChatInputBar extends ConsumerStatefulWidget {
  const ChatInputBar({super.key});

  @override
  ConsumerState<ChatInputBar> createState() => _ChatInputBarState();
}

class _ChatInputBarState extends ConsumerState<ChatInputBar> {
  final _controller = TextEditingController();
  final _focusNode = FocusNode();

  @override
  void dispose() {
    _controller.dispose();
    _focusNode.dispose();
    super.dispose();
  }

  void _send() {
    final text = _controller.text.trim();
    if (text.isEmpty) return;
    
    // Stop listening if we were listening
    ref.read(speechProvider.notifier).stopListening();
    
    ref.read(chatProvider.notifier).sendMessage(text);
    _controller.clear();
    _focusNode.unfocus();
  }

  @override
  Widget build(BuildContext context) {
    final isSending = ref.watch(chatIsSendingProvider);
    final speechState = ref.watch(speechProvider);
    final statusAsync = ref.watch(connectivityStatusProvider);
    final isOffline = statusAsync.value == AppConnectivityStatus.offline;

    // Auto-update text field with recognized text if listening
    // We only update if speech state text is not empty, avoiding clearing manual input
    ref.listen<SpeechState>(speechProvider, (previous, next) {
      if (next.isListening && next.recognizedText.isNotEmpty) {
        _controller.text = next.recognizedText;
        // move cursor to end
        _controller.selection = TextSelection.fromPosition(
          TextPosition(offset: _controller.text.length),
        );
      }
      if (next.error != null && previous?.error != next.error) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(next.error!)),
        );
      }
    });

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md, vertical: AppSpacing.sm),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          Expanded(
            child: Container(
              decoration: BoxDecoration(
                color: AppColors.inputBackground,
                borderRadius: BorderRadius.circular(24),
                border: speechState.isListening
                    ? Border.all(color: AppColors.primaryBlue, width: 1.5)
                    : null,
              ),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _controller,
                      focusNode: _focusNode,
                      maxLines: 4,
                      minLines: 1,
                      enabled: !isSending,
                      textInputAction: TextInputAction.send,
                      onSubmitted: (_) => _send(),
                      decoration: InputDecoration(
                        hintText: speechState.isListening 
                            ? 'Mendengarkan...' 
                            : 'Tanya info toko atau stok...',
                        contentPadding: const EdgeInsets.symmetric(
                          horizontal: AppSpacing.md,
                          vertical: 12,
                        ),
                        border: InputBorder.none,
                        enabledBorder: InputBorder.none,
                        focusedBorder: InputBorder.none,
                      ),
                      style: const TextStyle(fontSize: 14),
                    ),
                  ),
                  AppIconButton(
                    icon: speechState.isListening ? Icons.mic_off : Icons.mic,
                    color: speechState.isListening ? AppColors.error : AppColors.primaryBlue,
                    onTap: isSending
                        ? () {}
                        : () {
                            if (speechState.isListening) {
                              ref.read(speechProvider.notifier).stopListening();
                            } else {
                              ref.read(speechProvider.notifier).toggleListening();
                            }
                          },
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(width: AppSpacing.sm),
          Container(
            decoration: BoxDecoration(
              color: isSending ? AppColors.textMuted : AppColors.primaryBlue,
              shape: BoxShape.circle,
            ),
            child: AppIconButton(
              icon: Icons.send,
              color: Colors.white,
              onTap: isSending ? () {} : _send,
            ),
          ),
        ],
      ),
    );
  }
}
