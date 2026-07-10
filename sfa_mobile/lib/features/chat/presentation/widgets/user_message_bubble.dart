import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../app/theme/app_colors.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../../../app/theme/app_radius.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../data/models/chat_message_model.dart';
import '../providers/chat_provider.dart';

class UserMessageBubble extends ConsumerWidget {
  final ChatMessageModel message;

  const UserMessageBubble({super.key, required this.message});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.end,
      children: [
        Container(
          constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.75),
          padding: const EdgeInsets.all(AppSpacing.sm),
          decoration: BoxDecoration(
            color: message.status == MessageStatus.failed ? AppColors.error.withOpacity(0.8) : AppColors.userBubbleBackground,
            borderRadius: const BorderRadius.only(
              topLeft: AppRadius.circularLg,
              topRight: AppRadius.circularLg,
              bottomLeft: AppRadius.circularLg,
              bottomRight: AppRadius.circularSm,
            ),
          ),
          child: Text(
            message.text,
            style: AppTextStyles.bodyRegular.copyWith(color: AppColors.textOnDark),
          ),
        ),
        if (message.status == MessageStatus.sending)
          Padding(
            padding: const EdgeInsets.only(top: 4, right: 4),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const SizedBox(
                  width: 10,
                  height: 10,
                  child: CircularProgressIndicator(strokeWidth: 2, color: AppColors.textSecondary),
                ),
                const SizedBox(width: 4),
                Text('Mengirim...', style: AppTextStyles.caption),
              ],
            ),
          ),
        if (message.status == MessageStatus.failed)
          Padding(
            padding: const EdgeInsets.only(top: 4, right: 4),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text('Gagal dikirim', style: AppTextStyles.caption.copyWith(color: AppColors.error)),
                const SizedBox(width: 8),
                InkWell(
                  onTap: () => ref.read(chatProvider.notifier).retryMessage(message.id),
                  child: Row(
                    children: [
                      const Icon(Icons.refresh, size: 14, color: AppColors.primaryBlue),
                      const SizedBox(width: 2),
                      Text('Coba lagi', style: AppTextStyles.caption.copyWith(color: AppColors.primaryBlue, fontWeight: FontWeight.bold)),
                    ],
                  ),
                ),
              ],
            ),
          ),
        if (message.status == MessageStatus.pending)
          Padding(
            padding: const EdgeInsets.only(top: 4, right: 4),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.access_time, size: 12, color: AppColors.textSecondary),
                const SizedBox(width: 4),
                Text('Tertunda (offline)', style: AppTextStyles.caption.copyWith(fontStyle: FontStyle.italic)),
              ],
            ),
          ),
      ],
    );
  }
}
