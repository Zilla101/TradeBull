import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/app_theme.dart';
import '../../core/providers/theme_provider.dart';
import '../../core/widgets/app_card.dart';

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final themeMode = ref.watch(themeProvider);
    final isDark = themeMode == ThemeMode.dark;

    return Scaffold(
      appBar: AppBar(
        backgroundColor: theme.scaffoldBackgroundColor,
        elevation: 0,
        title: const Text('Settings', style: TextStyle(fontWeight: FontWeight.bold)),
        centerTitle: false,
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'APPEARANCE',
                style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
              ),
              const SizedBox(height: 12),
              AppCard(
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                child: Row(
                  children: [
                    const Icon(Icons.dark_mode_outlined, size: 22),
                    const SizedBox(width: 12),
                    const Expanded(child: Text('Dark Mode', style: TextStyle(fontWeight: FontWeight.w600))),
                    Switch(
                      value: isDark,
                      activeColor: AppTheme.primary,
                      onChanged: (v) => ref.read(themeProvider.notifier).setTheme(v ? ThemeMode.dark : ThemeMode.light),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 32),
              const Text(
                'AI CONFIGURATION',
                style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
              ),
              const SizedBox(height: 12),
              _SettingItem(icon: Icons.key_outlined, label: 'Claude API Key', value: 'Not configured'),
              const SizedBox(height: 8),
              _SettingItem(icon: Icons.bar_chart, label: 'CoinMarketCap API Key', value: 'Not configured'),
              const SizedBox(height: 8),
              _SettingItem(icon: Icons.telegram, label: 'Telegram Bot Token', value: 'Not configured'),
              const SizedBox(height: 32),
              const Text(
                'RISK MANAGEMENT',
                style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
              ),
              const SizedBox(height: 12),
              _SettingItem(icon: Icons.stop_circle_outlined, label: 'Max Drawdown per Trade', value: '2%'),
              const SizedBox(height: 8),
              _SettingItem(icon: Icons.trending_down, label: 'Bear Market Threshold', value: 'BTC -10% / 24h'),
              const SizedBox(height: 8),
              _SettingItem(icon: Icons.people_outline, label: 'Max Concurrent Positions', value: '3'),
              const SizedBox(height: 32),
              const Text(
                'ABOUT',
                style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
              ),
              const SizedBox(height: 12),
              _SettingItem(icon: Icons.info_outline, label: 'Version', value: '1.0.0-alpha'),
              const SizedBox(height: 8),
              _SettingItem(icon: Icons.security_outlined, label: 'Security Model', value: 'Non-custodial'),
            ],
          ),
        ),
      ),
    );
  }
}

class _SettingItem extends StatelessWidget {
  final IconData icon;
  final String label;
  final String value;

  const _SettingItem({required this.icon, required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return AppCard(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      child: Row(
        children: [
          Icon(icon, size: 20, color: Colors.grey),
          const SizedBox(width: 12),
          Expanded(child: Text(label, style: const TextStyle(fontWeight: FontWeight.w500))),
          Text(value, style: const TextStyle(color: Colors.grey, fontSize: 13)),
          const SizedBox(width: 4),
          const Icon(Icons.chevron_right, size: 18, color: Colors.grey),
        ],
      ),
    );
  }
}
