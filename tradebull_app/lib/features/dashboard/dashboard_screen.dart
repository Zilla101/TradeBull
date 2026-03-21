import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/app_theme.dart';
import '../../core/providers/theme_provider.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/app_button.dart';

/// Global wallet state provider
final walletAddressProvider = StateProvider<String?>((ref) => null);

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final connectedWallet = ref.watch(walletAddressProvider);
    final theme = Theme.of(context);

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
                  connectedWallet == null
                      ? _EmptyWalletState()
                      : _PortfolioCard(address: connectedWallet),
                  const SizedBox(height: 32),
                  if (connectedWallet != null) ...[
                    _SectionHeader(title: 'Active Trades', onSeeAll: () {}),
                    const SizedBox(height: 16),
                    _TradeCard(pair: 'BTC 5min >', price: '\$64,120.50', change: '+2.4%', isUp: true),
                    const SizedBox(height: 12),
                    _TradeCard(pair: 'ETH 5min >', price: '\$3,452.12', change: '-1.1%', isUp: false),
                    const SizedBox(height: 32),
                  ],
                  _SectionHeader(title: 'AI Smart Scanner'),
                  const SizedBox(height: 16),
                  _ScannerCard(
                    title: 'Arbitrage Gap Found',
                    description: 'YES + NO < \$0.98 on "Bitcoin above \$65k by Friday" market.',
                    confidence: 94,
                    signal: 'BUY_YES',
                  ),
                  const SizedBox(height: 12),
                  _ScannerCard(
                    title: 'Momentum Breakout',
                    description: 'ETH 5min chart showing false breakout — AI going short via NO.',
                    confidence: 78,
                    signal: 'BUY_NO',
                  ),
                  const SizedBox(height: 12),
                  _ScannerCard(
                    title: 'FOMC Event Detected',
                    description: 'Fed announcement in 2h — bot pausing all positions to avoid volatility.',
                    confidence: 99,
                    signal: 'AVOID',
                  ),
                  const SizedBox(height: 40),
                ]),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _HeaderSliver extends ConsumerWidget {
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final themeMode = ref.watch(themeProvider);

    return SliverToBoxAdapter(
      child: Padding(
        padding: const EdgeInsets.all(20.0),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            const Text(
              'TradeBull',
              style: TextStyle(fontSize: 24, fontWeight: FontWeight.w900, letterSpacing: -0.5),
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
                IconButton(
                  icon: const Icon(Icons.notifications_none, size: 22),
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

class _EmptyWalletState extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return AppCard(
      padding: const EdgeInsets.symmetric(vertical: 40, horizontal: 24),
      child: Column(
        children: [
          Icon(
            Icons.account_balance_wallet_outlined,
            size: 56,
            color: theme.brightness == Brightness.dark
                ? Colors.white.withOpacity(0.2)
                : Colors.black.withOpacity(0.15),
          ),
          const SizedBox(height: 16),
          const Text(
            'No Wallet Connected',
            style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 6),
          const Text(
            'Connect a wallet to start trading.\nThe AI bot will begin scanning once connected.',
            textAlign: TextAlign.center,
            style: TextStyle(color: Colors.grey, fontSize: 14, height: 1.5),
          ),
          const SizedBox(height: 24),
          AppButton(
            text: 'Connect Wallet',
            icon: Icons.link,
            onPressed: () {},
          ),
        ],
      ),
    );
  }
}

class _PortfolioCard extends StatelessWidget {
  final String address;
  const _PortfolioCard({required this.address});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final short = address.length > 10
        ? '${address.substring(0, 6)}...${address.substring(address.length - 4)}'
        : address;

    return AppCard(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text('Total Balance', style: TextStyle(color: Colors.grey, fontSize: 14)),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                  color: AppTheme.success.withOpacity(0.1),
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Row(
                  children: [
                    const Icon(Icons.circle, color: AppTheme.success, size: 8),
                    const SizedBox(width: 4),
                    Text(short, style: const TextStyle(color: AppTheme.success, fontSize: 11, fontWeight: FontWeight.bold)),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          const Text(
            '\$1,248,392.12',
            style: TextStyle(fontSize: 32, fontWeight: FontWeight.w800, letterSpacing: -1),
          ),
          const SizedBox(height: 8),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
            decoration: BoxDecoration(
              color: AppTheme.success.withOpacity(0.1),
              borderRadius: BorderRadius.circular(8),
            ),
            child: const Text(
              '+\$12,402.20  +1.2% today',
              style: TextStyle(color: AppTheme.success, fontWeight: FontWeight.bold, fontSize: 12),
            ),
          ),
          const SizedBox(height: 24),
          Row(
            children: [
              Expanded(child: AppButton(text: 'Deposit', icon: Icons.add, onPressed: () {})),
              const SizedBox(width: 12),
              Expanded(child: AppButton(text: 'Trade', icon: Icons.swap_horiz, isSecondary: true, onPressed: () {})),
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
        Text(title, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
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
                child: const Icon(Icons.bar_chart, color: AppTheme.primary, size: 18),
              ),
              const SizedBox(width: 12),
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(pair, style: const TextStyle(fontWeight: FontWeight.bold)),
                  const Text('Polymarket', style: TextStyle(fontSize: 12, color: Colors.grey)),
                ],
              ),
            ],
          ),
          Column(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text(price, style: const TextStyle(fontWeight: FontWeight.bold)),
              Text(change,
                  style: TextStyle(
                      color: isUp ? AppTheme.success : AppTheme.error,
                      fontSize: 12,
                      fontWeight: FontWeight.bold)),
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
  final String signal;

  const _ScannerCard({
    required this.title,
    required this.description,
    required this.confidence,
    required this.signal,
  });

  Color _signalColor() {
    switch (signal) {
      case 'BUY_YES': return AppTheme.success;
      case 'BUY_NO': return AppTheme.error;
      case 'HOLD': return Colors.amber;
      case 'AVOID': return Colors.grey;
      default: return Colors.grey;
    }
  }

  @override
  Widget build(BuildContext context) {
    return AppCard(
      border: Border.all(color: _signalColor().withOpacity(0.25)),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Icon(Icons.bolt, color: _signalColor(), size: 15),
                  const SizedBox(width: 4),
                  Text('AI DECISION', style: TextStyle(color: _signalColor(), fontSize: 10, fontWeight: FontWeight.bold)),
                ],
              ),
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                    decoration: BoxDecoration(
                      color: _signalColor().withOpacity(0.1),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(signal,
                        style: TextStyle(color: _signalColor(), fontSize: 10, fontWeight: FontWeight.w800)),
                  ),
                  const SizedBox(width: 8),
                  Text('$confidence%', style: const TextStyle(fontSize: 10, color: Colors.grey)),
                ],
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(title, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15)),
          const SizedBox(height: 4),
          Text(description, style: const TextStyle(color: Colors.grey, fontSize: 13, height: 1.4)),
        ],
      ),
    );
  }
}
