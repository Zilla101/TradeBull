import 'package:flutter/material.dart';

class AppColors {
  // Backgrounds
  static const Color background = Color(0xFF0A0A0B);
  static const Color surface = Color(0xFF161618);
  static const Color surfaceLight = Color(0xFF1F1F22);

  // Brand Colors
  static const Color primary = Color(0xFF00F2FF); // Neon Cyan
  static const Color primaryDark = Color(0xFF0099A1);
  static const Color secondary = Color(0xFF7000FF); // Electric Purple
  
  // Accents (The "Trillion Dollar" feel)
  static const Color gold = Color(0xFFFFD700);
  static const Color goldAccent = Color(0xFFFFB800);
  
  // Status Colors
  static const Color success = Color(0xFF00FFA3);
  static const Color error = Color(0xFFFF3B3B);
  static const Color warning = Color(0xFFFFCC00);

  // Text Colors
  static const Color textPrimary = Color(0xFFFFFFFF);
  static const Color textSecondary = Color(0xFF8E8E93);
  static const Color textTertiary = Color(0xFF48484A);

  // Glassmorphism
  static const Color glassBorder = Color(0x33FFFFFF);
  static const Color glassBackground = Color(0x1AFFFFFF);

  // Gradients
  static const LinearGradient primaryGradient = LinearGradient(
    colors: [primary, secondary],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );

  static const LinearGradient goldGradient = LinearGradient(
    colors: [gold, goldAccent],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );
}
