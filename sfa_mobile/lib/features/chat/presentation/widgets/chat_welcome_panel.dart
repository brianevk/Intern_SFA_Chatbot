import 'package:flutter/material.dart';
import '../../../../shared/widgets/app_card.dart';
import '../../../../app/theme/app_colors.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../../../app/theme/app_spacing.dart';

class ChatWelcomePanel extends StatelessWidget {
  const ChatWelcomePanel({super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: AppSpacing.lg),
      child: AppCard(
        backgroundColor: AppColors.primaryBlue.withOpacity(0.05),
        hasBorder: false,
        hasShadow: false,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.waving_hand, color: AppColors.warning, size: 20),
                const SizedBox(width: AppSpacing.sm),
                Text('Selamat pagi, Brian!', style: AppTextStyles.sectionTitle),
              ],
            ),
            const SizedBox(height: AppSpacing.sm),
            Text(
              'Saya siap membantu Anda cek stok, memantau piutang toko, dan menentukan prioritas outlet hari ini.',
              style: AppTextStyles.bodyRegular.copyWith(height: 1.4),
            ),
            const SizedBox(height: AppSpacing.md),
            Text('Mode: Sales Visit | Area: Kemanggisan', style: AppTextStyles.smallLabel),
          ],
        ),
      ),
    );
  }
}
