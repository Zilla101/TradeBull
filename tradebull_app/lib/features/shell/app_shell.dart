import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/app_theme.dart';
import '../../core/providers/theme_provider.dart';
import '../dashboard/dashboard_screen.dart';
import '../markets/markets_screen.dart';
import '../scanner/scanner_screen.dart';
import '../wallet/wallet_screen.dart';
import 'settings_screen.dart';
import '../../core/widgets/animated_mesh_background.dart';

final currentTabProvider = StateProvider<int>((ref) => 0);

class AppShell extends ConsumerWidget {
  const AppShell({super.key});

  static final List<({String label, IconData icon, IconData activeIcon, Widget screen})> tabs = [
    (label: 'Home',    icon: Icons.home_outlined,                 activeIcon: Icons.home,                 screen: const DashboardScreen()),
    (label: 'Markets', icon: Icons.bar_chart_outlined,            activeIcon: Icons.bar_chart,             screen: const MarketsScreen()),
    (label: 'Scanner', icon: Icons.radar_outlined,                activeIcon: Icons.radar,                 screen: const ScannerScreen()),
    (label: 'Wallets', icon: Icons.account_balance_wallet_outlined, activeIcon: Icons.account_balance_wallet, screen: const WalletScreen()),
    (label: 'Settings',icon: Icons.settings_outlined,             activeIcon: Icons.settings,              screen: const SettingsScreen()),
  ];

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final currentTab = ref.watch(currentTabProvider);
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return LayoutBuilder(
      builder: (context, constraints) {
        final isWide = constraints.maxWidth >= 800;

        final screens = AnimatedMeshBackground(
          child: IndexedStack(
            index: currentTab,
            children: tabs.map((t) => t.screen).toList(),
          ),
        );

        if (isWide) {
          return Scaffold(
            body: Row(
              children: [
                _SidebarNav(currentTab: currentTab, isDark: isDark, ref: ref),
                Expanded(child: screens),
              ],
            ),
          );
        }

        // Mobile
        return Scaffold(
          backgroundColor: isDark ? AppTheme.darkBackground : AppTheme.lightBackground, // Base color behind mesh
          body: screens,
          bottomNavigationBar: Container(
            decoration: BoxDecoration(
              border: Border(top: BorderSide(
                color: isDark ? AppTheme.darkBorder : AppTheme.lightBorder,
              )),
            ),
            child: NavigationBarTheme(
              data: NavigationBarThemeData(
                backgroundColor: isDark ? AppTheme.darkSurface : Colors.white, // Use dynamic background
                indicatorColor: AppTheme.primary.withOpacity(0.15),
                labelTextStyle: MaterialStateProperty.resolveWith((states) {
                  if (states.contains(MaterialState.selected)) {
                    return const TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: AppTheme.primary, letterSpacing: 1);
                  }
                  return const TextStyle(fontSize: 11, fontWeight: FontWeight.normal, color: Colors.grey, letterSpacing: 1);
                }),
                iconTheme: MaterialStateProperty.resolveWith((states) {
                  if (states.contains(MaterialState.selected)) {
                    return const IconThemeData(color: AppTheme.primary);
                  }
                  return const IconThemeData(color: Colors.grey);
                }),
              ),
              child: NavigationBar(
                selectedIndex: currentTab,
                onDestinationSelected: (idx) => ref.read(currentTabProvider.notifier).state = idx,
                destinations: tabs.map((t) => NavigationDestination(
                  icon: Icon(t.icon),
                  selectedIcon: Icon(t.activeIcon),
                  label: t.label.toUpperCase(),
                )).toList(),
              ),
            ),
          ),
        );
      },
    );
  }
}

class _SidebarNav extends ConsumerWidget {
  final int currentTab;
  final bool isDark;
  final WidgetRef ref;

  const _SidebarNav({required this.currentTab, required this.isDark, required this.ref});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final themeMode = ref.watch(themeProvider);

    return Scaffold(
      backgroundColor: isDark ? AppTheme.darkBackground : AppTheme.lightBackground,
      body: Container(
        width: 220,
        decoration: BoxDecoration(
        color: isDark ? AppTheme.darkSurface : Colors.white,
        border: Border(
          right: BorderSide(color: isDark ? AppTheme.darkBorder : AppTheme.lightBorder),
        ),
      ),
      child: SafeArea(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const SizedBox(height: 24),
            // Logo
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 18),
              child: Row(children: [
                ClipRRect(
                  borderRadius: BorderRadius.circular(10),
                  child: Image.asset(
                    'assets/logo.jpg',
                    width: 34, height: 34,
                    errorBuilder: (_, __, ___) => Container(
                      width: 34, height: 34,
                      decoration: BoxDecoration(
                        gradient: const LinearGradient(colors: [AppTheme.primary, Color(0xFF7B3FF2)]),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: const Icon(Icons.bolt, color: Colors.white, size: 20),
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                const Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('TradeBull', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w900, letterSpacing: -0.5)),
                    Text('AI Trading', style: TextStyle(fontSize: 10, color: Colors.grey)),
                  ],
                ),
              ]),
            ),
            const SizedBox(height: 28),

            // Nav items
            Expanded(
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 10),
                child: Column(
                  children: AppShell.tabs.asMap().entries.map((e) {
                    final i = e.key;
                    final tab = e.value;
                    final isActive = currentTab == i;
                    return _SideItem(
                      icon: isActive ? tab.activeIcon : tab.icon,
                      label: tab.label,
                      isActive: isActive,
                      onTap: () => ref.read(currentTabProvider.notifier).state = i,
                    );
                  }).toList(),
                ),
              ),
            ),

            // Live indicator
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 18),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                decoration: BoxDecoration(
                  color: AppTheme.success.withOpacity(0.08),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: AppTheme.success.withOpacity(0.2)),
                ),
                child: Row(children: [
                  Container(
                    width: 8, height: 8,
                    decoration: const BoxDecoration(color: AppTheme.success, shape: BoxShape.circle),
                  ),
                  const SizedBox(width: 8),
                  const Text('AI Bot Online', style: TextStyle(color: AppTheme.success, fontSize: 12, fontWeight: FontWeight.bold)),
                ]),
              ),
            ),
            const SizedBox(height: 10),

            // Theme toggle
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 10),
              child: _SideItem(
                icon: themeMode == ThemeMode.dark ? Icons.light_mode_outlined : Icons.dark_mode_outlined,
                label: themeMode == ThemeMode.dark ? 'Light Mode' : 'Dark Mode',
                isActive: false,
                onTap: () => ref.read(themeProvider.notifier).toggleTheme(),
              ),
            ),
            const SizedBox(height: 16),
          ],
        ),
      ),
      ),
    );
  }
}

class _SideItem extends StatefulWidget {
  final IconData icon;
  final String label;
  final bool isActive;
  final VoidCallback onTap;
  const _SideItem({required this.icon, required this.label, required this.isActive, required this.onTap});

  @override
  State<_SideItem> createState() => _SideItemState();
}

class _SideItemState extends State<_SideItem> {
  bool _hovered = false;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 2),
      child: MouseRegion(
        onEnter: (_) => setState(() => _hovered = true),
        onExit: (_) => setState(() => _hovered = false),
        cursor: SystemMouseCursors.click,
        child: GestureDetector(
          onTap: widget.onTap,
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 180),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
            decoration: BoxDecoration(
              color: widget.isActive
                  ? AppTheme.primary.withOpacity(0.12)
                  : _hovered
                      ? Colors.grey.withOpacity(0.07)
                      : Colors.transparent,
              borderRadius: BorderRadius.circular(12),
            ),
            child: Row(children: [
              Icon(widget.icon, size: 20,
                  color: widget.isActive ? AppTheme.primary : Colors.grey),
              const SizedBox(width: 12),
              Text(
                widget.label,
                style: TextStyle(
                  fontSize: 14,
                  fontWeight: widget.isActive ? FontWeight.w700 : FontWeight.w500,
                  color: widget.isActive ? AppTheme.primary : Colors.grey,
                ),
              ),
            ]),
          ),
        ),
      ),
    );
  }
}
