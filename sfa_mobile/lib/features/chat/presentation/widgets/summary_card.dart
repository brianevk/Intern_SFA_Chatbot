import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../shared/widgets/app_card.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../../../app/theme/app_colors.dart';
import '../providers/chat_ui_provider.dart';

class SummaryCardStub extends ConsumerWidget {
  final String messageId;

  const SummaryCardStub({super.key, required this.messageId});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final expansionKey = '${messageId}_summary';
    final isExpanded = ref.watch(expandedCardsProvider).contains(expansionKey);

    return Container(
      width: MediaQuery.of(context).size.width * 0.85,
      margin: const EdgeInsets.only(bottom: AppSpacing.xs),
      child: AppCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            InkWell(
              onTap: () => ref.read(expandedCardsProvider.notifier).toggle(expansionKey),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.analytics_outlined, color: AppColors.primaryBlue, size: 18),
                      const SizedBox(width: AppSpacing.xs),
                      Text('Ringkasan Briefing', style: AppTextStyles.cardTitle),
                    ],
                  ),
                  Icon(
                    isExpanded ? Icons.expand_less : Icons.expand_more,
                    color: AppColors.textSecondary,
                  ),
                ],
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            Text('• Target penjualan tercapai 85%', style: AppTextStyles.bodyRegular),
            
            if (isExpanded) ...[
              const SizedBox(height: 4),
              Text('• 4 toko prioritas belum dikunjungi', style: AppTextStyles.bodyRegular),
              const SizedBox(height: 4),
              Text('• Fokus penawaran: Promo Indomie Kuah', style: AppTextStyles.bodyRegular),
              const SizedBox(height: AppSpacing.sm),
              Text('Tingkatkan kunjungan di siang hari untuk mengejar target.', style: AppTextStyles.caption),
            ],
          ],
        ),
      ),
    );
  }
}
