import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import '../../../../app/theme/app_colors.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../../../app/theme/app_radius.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../../../shared/widgets/app_card.dart';

class AiTextBubble extends StatelessWidget {
  final String text;
  final bool isError;

  const AiTextBubble({super.key, required this.text, this.isError = false});

  @override
  Widget build(BuildContext context) {
    final bgColor = isError
        ? AppColors.error.withOpacity(0.08)
        : AppColors.aiBubbleBackground;
    final textColor = isError ? AppColors.error : AppColors.textPrimary;

    return Container(
      constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.85),
      child: AppCard(
        padding: const EdgeInsets.all(AppSpacing.sm),
        radius: AppRadius.lg,
        backgroundColor: bgColor,
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (isError)
              const Padding(
                padding: EdgeInsets.only(right: 6, top: 2),
                child: Icon(Icons.error_outline, size: 16, color: AppColors.error),
              ),
            Flexible(
              child: MarkdownBody(
                data: text,
                styleSheet: MarkdownStyleSheet(
                  p: AppTextStyles.bodyRegular.copyWith(color: textColor, height: 1.5),
                  strong: AppTextStyles.bodyRegular.copyWith(color: textColor, fontWeight: FontWeight.bold, height: 1.5),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
