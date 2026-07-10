import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import '../../../../app/theme/app_colors.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../data/models/chat_message_model.dart';

class StreamingMessageBubble extends StatelessWidget {
  final ChatMessageModel message;

  const StreamingMessageBubble({super.key, required this.message});

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: AppSpacing.sm),
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: AppColors.surfaceBackground,
        borderRadius: BorderRadius.circular(16).copyWith(topLeft: const Radius.circular(4)),
        border: Border.all(color: AppColors.borderSubtle),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              const SizedBox(
                width: 12,
                height: 12,
                child: CircularProgressIndicator(strokeWidth: 2, color: AppColors.primaryBlue),
              ),
              const SizedBox(width: AppSpacing.sm),
              Text(
                'Menyusun jawaban...',
                style: AppTextStyles.caption.copyWith(color: AppColors.primaryBlue, fontStyle: FontStyle.italic),
              ),
            ],
          ),
          if (message.text.isNotEmpty) ...[
            const SizedBox(height: AppSpacing.sm),
            MarkdownBody(
              data: message.text,
              styleSheet: MarkdownStyleSheet(
                p: AppTextStyles.bodyRegular,
                strong: AppTextStyles.bodyRegular.copyWith(fontWeight: FontWeight.bold),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
