import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../shared/widgets/app_card.dart';
import '../../../../shared/widgets/secondary_button.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../../../app/theme/app_colors.dart';
import '../providers/chat_ui_provider.dart';

class RecommendationCardStub extends ConsumerWidget {
  final String messageId;

  const RecommendationCardStub({super.key, required this.messageId});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final expansionKey = '${messageId}_recommendation';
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
                      const Icon(Icons.lightbulb_outline, color: AppColors.warning, size: 18),
                      const SizedBox(width: AppSpacing.xs),
                      Text('Rekomendasi Tindakan', style: AppTextStyles.cardTitle),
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
            Text('1. Kunjungi Toko Makmur lebih awal untuk penagihan piutang.', style: AppTextStyles.bodyRegular),
            
            if (isExpanded) ...[
              const SizedBox(height: 4),
              Text('2. Tawarkan promo Indomie Kuah kepada Toko Makmur dan Toko Rezeki.', style: AppTextStyles.bodyRegular),
              const SizedBox(height: 4),
              Text('3. Lakukan pengecekan stok di Gudang Pusat sebelum berangkat.', style: AppTextStyles.bodyRegular),
            ] else ...[
              const SizedBox(height: 4),
              Text('+ 2 rekomendasi lainnya...', style: AppTextStyles.caption),
            ],
            
            const SizedBox(height: AppSpacing.md),
            SecondaryButton(
              label: 'Tandai Selesai',
              onPressed: () {},
            ),
          ],
        ),
      ),
    );
  }
}
