import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/app_theme.dart';
import '../../core/providers/theme_provider.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/app_button.dart';

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return Scaffold(
      backgroundColor: theme.scaffoldBackgroundColor,
      body: SafeArea(
        child: CustomScrollView(
          slivers: [
            _HeaderSliver(),
            SliverPadding(
              padding: const EdgeInsets.symmetric(horizontal: 20.0),
              sliver: SliverList(
                delegate: SliverChildListDelegate([
                  const SizedBox(height: 20),
                  _PortfolioCard(),
                  const SizedBox(height: 32),
                  _SectionHeader(title: 'Active Trades', onSeeAll: () {}),
                  const SizedBox(height: 16),
                  _TradeCard(pair: 'BTC/USD', price: '\$64,120.50', change: '+2.4%', isUp: true),
                  const SizedBox(height: 12),
                  _TradeCard(pair: 'ETH/USD', price: '\$3,452.12', change: '-1.1%', isUp: false),
                  const SizedBox(height: 32),
                  _SectionHeader(title: 'AI Smart Scanner'),
                  const SizedBox(height: 16),
                  _ScannerCard(
                    title: 'Arbitrage Opportunity',
                    description: 'YES + NO < \$0.98 on "FOMC Rate Hike" market.',
                    confidence: 94,
                  ),
                  const SizedBox(height: 12),
                  _ScannerCard(
                    title: 'Momentum Alert',
                    description: 'BTC 5m momentum is breaking bullish. AI recommends long.',
                    confidence: 82,
                  ),
                  const SizedBox(height: 40),
                ]),
              ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: _SimpleBottomBar(),
    );
  }
}

class _HeaderSliver extends ConsumerWidget {
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final themeMode = ref.watch(themeProvider);

    return SliverToBoxAdapter(
      child: Padding(
        padding: const EdgeInsets.all(20.0),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            const Text(
              'TradeBull',
              style: TextStyle(
                fontSize: 24,
                fontWeight: FontWeight.w900,
                letterSpacing: -0.5,
              ),
            ),
            Row(
              children: [
                IconButton(
                  icon: Icon(
                    themeMode == ThemeMode.dark ? Icons.light_mode_outlined : Icons.dark_mode_outlined,
                    size: 22,
                  ),
                  onPressed: () => ref.read(themeProvider.notifier).toggleTheme(),
                ),
                const SizedBox(width: 8),
                IconButton(
                  icon: const Icon(Icons.account_balance_wallet_outlined, size: 22),
                  onPressed: () {},
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _PortfolioCard extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    
    return AppCard(
      padding: const EdgeInsets.all(24),
      color: theme.brightness == Brightness.dark ? AppTheme.darkSurface : Colors.white,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                'Total Balance',
                style: TextStyle(color: theme.textTheme.bodyMedium?.color, fontSize: 14),
              ),
              const Icon(Icons.visibility_outlined, size: 18, color: Colors.grey),
            ],
          ),
          const SizedBox(height: 8),
          const Text(
            '\$1,248,392.12',
            style: TextStyle(
              fontSize: 32,
              fontWeight: FontWeight.w800,
              letterSpacing: -1,
            ),
          ),
          const SizedBox(height: 8),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
            decoration: BoxDecoration(
              color: AppTheme.success.withOpacity(0.1),
              borderRadius: BorderRadius.circular(8),
            ),
            child: const Text(
              '+\$12,402.20 (1.2%)',
              style: TextStyle(color: AppTheme.success, fontWeight: FontWeight.bold, fontSize: 12),
            ),
          ),
          const SizedBox(height: 24),
          Row(
            children: [
              Expanded(
                child: AppButton(
                  text: 'Deposit',
                  icon: Icons.add,
                  onPressed: () {},
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: AppButton(
                  text: 'Trade',
                  icon: Icons.swap_horiz,
                  isSecondary: true,
                  onPressed: () {},
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _SectionHeader extends StatelessWidget {
  final String title;
  final VoidCallback? onSeeAll;

  const _SectionHeader({required this.title, this.onSeeAll});

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(
          title,
          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
        if (onSeeAll != null)
          TextButton(
            onPressed: onSeeAll,
            child: const Text('See All', style: TextStyle(color: AppTheme.primary, fontWeight: FontWeight.bold)),
          ),
      ],
    );
  }
}

class _TradeCard extends StatelessWidget {
  final String pair;
  final String price;
  final String change;
  final bool isUp;

  const _TradeCard({required this.pair, required this.price, required this.change, required this.isUp});

  @override
  Widget build(BuildContext context) {
    return AppCard(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Row(
            children: [
              CircleAvatar(
                radius: 18,
                backgroundColor: AppTheme.primary.withOpacity(0.1),
                child: const Icon(Icons.currency_bitcoin, color: AppTheme.primary, size: 20),
              ),
              const SizedBox(width: 12),
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(pair, style: const TextStyle(fontWeight: FontWeight.bold)),
                  const Text('Binance', style: TextStyle(fontSize: 12, color: Colors.grey)),
                ],
              ),
            ],
          ),
          Column(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text(price, style: const TextStyle(fontWeight: FontWeight.bold)),
              Text(
                change,
                style: TextStyle(
                  color: isUp ? AppTheme.success : AppTheme.error,
                  fontSize: 12,
                  fontWeight: FontWeight.bold,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _ScannerCard extends StatelessWidget {
  final String title;
  final String description;
  final int confidence;

  const _ScannerCard({required this.title, required this.description, required this.confidence});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return AppCard(
      border: Border.all(color: AppTheme.primary.withOpacity(0.2)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: const [
                  Icon(Icons.bolt, color: AppTheme.primary, size: 16),
                  SizedBox(width: 4),
                  Text(
                    'AI SIGNAL',
                    style: TextStyle(color: AppTheme.primary, fontSize: 10, fontWeight: FontWeight.bold),
                  ),
                ],
              ),
              Text('$confidence% Confidence', style: const TextStyle(fontSize: 10, color: Colors.grey)),
            ],
          ),
          const SizedBox(height: 8),
          Text(title, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
          const SizedBox(height: 4),
          Text(description, style: TextStyle(color: theme.textTheme.bodyMedium?.color, fontSize: 13)),
        ],
      ),
    );
  }
}

class _SimpleBottomBar extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return BottomNavigationBar(
      elevation: 0,
      backgroundColor: theme.scaffoldBackgroundColor,
      type: BottomNavigationBarType.fixed,
      selectedItemColor: AppTheme.primary,
      unselectedItemColor: Colors.grey,
      showSelectedLabels: true,
      showUnselectedLabels: true,
      selectedLabelStyle: const TextStyle(fontSize: 10, fontWeight: FontWeight.bold),
      unselectedLabelStyle: const TextStyle(fontSize: 10),
      items: const [
        BottomNavigationBarItem(icon: Icon(Icons.wallet), label: 'Wallet'),
        BottomNavigationBarItem(icon: Icon(Icons.radar), label: 'Scanner'),
        BottomNavigationBarItem(icon: Icon(Icons.auto_graph), label: 'AI Strategy'),
        BottomNavigationBarItem(icon: Icon(Icons.person_outline), label: 'Settings'),
      ],
    );
  }
}
