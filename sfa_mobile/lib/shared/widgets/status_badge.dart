import 'package:flutter/material.dart';
import '../../app/theme/app_colors.dart';
import '../../app/theme/app_text_styles.dart';
import '../../app/theme/app_radius.dart';

enum BadgeStatus { success, warning, error, info }

class StatusBadge extends StatelessWidget {
  final String text;
  final BadgeStatus status;

  const StatusBadge({
    super.key,
    required this.text,
    this.status = BadgeStatus.info,
  });

  Color get _color {
    switch (status) {
      case BadgeStatus.success: return AppColors.success;
      case BadgeStatus.warning: return AppColors.warning;
      case BadgeStatus.error: return AppColors.error;
      case BadgeStatus.info: return AppColors.info;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: _color.withOpacity(0.1),
        borderRadius: BorderRadius.circular(AppRadius.sm),
        border: Border.all(color: _color.withOpacity(0.3)),
      ),
      child: Text(
        text,
        style: AppTextStyles.smallLabel.copyWith(color: _color),
      ),
    );
  }
}
