import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'app_colors.dart';

class AppTextStyles {
  static TextStyle get _base => GoogleFonts.inter(color: AppColors.textPrimary);

  static TextStyle appTitle = _base.copyWith(fontSize: 20, fontWeight: FontWeight.w700);
  static TextStyle screenTitle = _base.copyWith(fontSize: 24, fontWeight: FontWeight.w700);
  static TextStyle sectionTitle = _base.copyWith(fontSize: 16, fontWeight: FontWeight.w600);
  static TextStyle cardTitle = _base.copyWith(fontSize: 14, fontWeight: FontWeight.w600);
  static TextStyle bodyRegular = _base.copyWith(fontSize: 14, fontWeight: FontWeight.w400);
  static TextStyle bodyMedium = _base.copyWith(fontSize: 14, fontWeight: FontWeight.w500);
  static TextStyle caption = _base.copyWith(fontSize: 12, fontWeight: FontWeight.w400, color: AppColors.textSecondary);
  static TextStyle smallLabel = _base.copyWith(fontSize: 10, fontWeight: FontWeight.w500, color: AppColors.textSecondary);
  static TextStyle buttonText = _base.copyWith(fontSize: 14, fontWeight: FontWeight.w600, color: AppColors.textOnDark);
  static TextStyle inputText = _base.copyWith(fontSize: 14, fontWeight: FontWeight.w400);
  static TextStyle chipText = _base.copyWith(fontSize: 13, fontWeight: FontWeight.w500);
}
