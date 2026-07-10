import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../../app/theme/app_colors.dart';
import '../../../../app/theme/app_text_styles.dart';
import '../../../../app/theme/app_spacing.dart';
import '../../../../shared/widgets/app_icon_button.dart';
import '../providers/chat_provider.dart';
import '../providers/connectivity_provider.dart';
import '../../../../core/services/connectivity_service.dart';
import 'pinned_results_sheet.dart';
import 'session_switcher_sheet.dart';

class ChatHeader extends ConsumerWidget {
  const ChatHeader({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Container(
      color: AppColors.surfaceBackground,
      child: SafeArea(
        bottom: false,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md, vertical: AppSpacing.sm),
          decoration: const BoxDecoration(
            border: Border(bottom: BorderSide(color: AppColors.borderSubtle)),
          ),
          child: Row(
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  color: AppColors.primaryBlue.withOpacity(0.1),
                  shape: BoxShape.circle,
                ),
                child: const Icon(Icons.support_agent, color: AppColors.primaryBlue, size: 24),
              ),
              const SizedBox(width: AppSpacing.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Text('SFA Sales Co-Pilot', style: AppTextStyles.appTitle.copyWith(fontSize: 16)),
                    const SizedBox(height: 2),
                    Consumer(
                      builder: (context, ref, child) {
                        final statusAsync = ref.watch(connectivityStatusProvider);
                        final isOffline = statusAsync.value == AppConnectivityStatus.offline;
                        
                        return Row(
                          children: [
                            Container(
                              width: 8,
                              height: 8,
                              decoration: BoxDecoration(
                                color: isOffline ? AppColors.error : AppColors.success,
                                shape: BoxShape.circle,
                              ),
                            ),
                            const SizedBox(width: 4),
                            Text(
                              isOffline ? 'Mode Offline (Pesan antre)' : 'AI Assistant for Sales Operations', 
                              style: AppTextStyles.caption.copyWith(
                                color: isOffline ? AppColors.error : AppColors.textSecondary,
                                fontStyle: isOffline ? FontStyle.italic : FontStyle.normal,
                              ),
                            ),
                          ],
                        );
                      }
                    ),
                  ],
                ),
              ),
              AppIconButton(
                icon: Icons.history,
                onTap: () {
                  showModalBottomSheet(
                    context: context,
                    isScrollControlled: true,
                    backgroundColor: Colors.transparent,
                    builder: (_) => const SessionSwitcherSheet(),
                  );
                },
              ),
              AppIconButton(
                icon: Icons.bookmark_outline,
                onTap: () {
                  showModalBottomSheet(
                    context: context,
                    isScrollControlled: true,
                    backgroundColor: Colors.transparent,
                    builder: (_) => const PinnedResultsSheet(),
                  );
                },
              ),
              AppIconButton(
                icon: Icons.add,
                color: AppColors.primaryBlue,
                onTap: () {
                  ref.read(chatProvider.notifier).createNewSession();
                },
              ),
            ],
          ),
        ),
      ),
    );
  }
}
