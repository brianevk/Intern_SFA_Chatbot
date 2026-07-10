import 'package:flutter/material.dart';
import 'app_colors.dart';

class AppElevation {
  static List<BoxShadow> cardShadow = [
    BoxShadow(
      color: AppColors.textPrimary.withOpacity(0.04),
      blurRadius: 8,
      offset: const Offset(0, 2),
    ),
  ];

  static List<BoxShadow> floatingInputShadow = [
    BoxShadow(
      color: AppColors.textPrimary.withOpacity(0.08),
      blurRadius: 16,
      offset: const Offset(0, -4),
    ),
  ];
}
