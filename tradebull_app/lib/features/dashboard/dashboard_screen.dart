import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/app_theme.dart';
import '../../core/providers/theme_provider.dart';
import '../../core/providers/wallet_list_provider.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/liquid_button.dart';
import '../../core/widgets/portfolio_chart.dart';
import '../../features/ai/ai_allocation_sheet.dart';
import '../shell/app_shell.dart';
import '../deposit/deposit_screen.dart';

class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final wallets = ref.watch(walletListProvider);
    final hasWallet = wallets.isNotEmpty;
    final primaryWallet = wallets.where((w) => w.isPrimary);
    final wallet = hasWallet ? (primaryWallet.isNotEmpty ? primaryWallet.first : wallets.first) : null;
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
                  hasWallet
                      ? _PortfolioCard(wallet: wallet!)
                      : _EmptyWalletState(),

                  const SizedBox(height: 24),
                  if (hasWallet) const PortfolioChart(),

                  const SizedBox(height: 32),
                  if (hasWallet) ...[
                    // AI Autotrade Section
                    AppCard(
                      color: AppTheme.primary.withOpacity(0.05),
                      border: Border.all(color: AppTheme.primary.withOpacity(0.3)),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Icon(Icons.auto_awesome, color: AppTheme.primary, size: 24),
                              const SizedBox(width: 12),
                              const Text('AI Auto-Trade', style: TextStyle(fontWeight: FontWeight.w900, fontSize: 18)),
                            ],
                          ),
                          const SizedBox(height: 8),
                          const Text(
                            'Allocate funds and let the autonomous AI scan, enter, and exit Polymarket opportunities automatically.',
                            style: TextStyle(color: Colors.grey, fontSize: 13, height: 1.4),
                          ),
                          const SizedBox(height: 20),
                          LiquidButton(
                            text: 'Allocate AI Funds',
                            icon: Icons.rocket_launch,
                            onPressed: () => AIAllocationSheet.show(context, wallet!),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 32),
                  ],

                  if (hasWallet) ...[
                    _SectionHeader(
                      title: 'Active Trades',
                      onSeeAll: () => ref.read(currentTabProvider.notifier).state = 2,
                    ),
                    const SizedBox(height: 16),
                    const _TradeCard(pair: 'BTC/USDC 5min', price: '\$64,231.20', change: '+2.4%', isUp: true),
                    const SizedBox(height: 10),
                    const _TradeCard(pair: 'ETH/USDC 5min', price: '\$3,421.15', change: '-1.2%', isUp: false),
                    const SizedBox(height: 10),
                    const _TradeCard(pair: 'SOL Prediction', price: '\$0.72', change: '+5.1%', isUp: true),
                    const SizedBox(height: 32),
                  ],

                  _SectionHeader(
                    title: 'AI Smart Scanner',
                    onSeeAll: () => ref.read(currentTabProvider.notifier).state = 2,
                  ),
                  const SizedBox(height: 16),
                  const _ScannerCard(
                    title: 'Arbitrage Gap Found',
                    description: 'YES + NO = \$0.96 on "Bitcoin above \$65k by Friday". Entering immediately.',
                    confidence: 94,
                    signal: 'BUY_YES',
                  ),
                  const SizedBox(height: 10),
                  const _ScannerCard(
                    title: 'False Breakout — ETH',
                    description: 'ETH 5-min chart showing false breakout. AI entering NO position.',
                    confidence: 78,
                    signal: 'BUY_NO',
                  ),
                  const SizedBox(height: 10),
                  const _ScannerCard(
                    title: 'FOMC Window Detected',
                    description: 'Fed announcement in 2h. Bot pausing all new positions.',
                    confidence: 99,
                    signal: 'AVOID',
                  ),
                  const SizedBox(height: 10),
                  const _ScannerCard(
                    title: 'Momentum Confirmed',
                    description: 'BTC momentum confirmed but spread not favorable yet. Monitoring.',
                    confidence: 65,
                    signal: 'HOLD',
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
    final wallets = ref.watch(walletListProvider);
    final verifiedCount = wallets.where((w) => w.isVerified).length;

    return SliverToBoxAdapter(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 0),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'TradeBull',
                  style: TextStyle(fontSize: 26, fontWeight: FontWeight.w900, letterSpacing: -0.5),
                ),
                if (wallets.isNotEmpty)
                  Text(
                    '$verifiedCount/${wallets.length} wallet${wallets.length > 1 ? 's' : ''} verified',
                    style: const TextStyle(color: Colors.grey, fontSize: 12),
                  ),
              ],
            ),
            Row(
              children: [
                // AI Bot status pill
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                  decoration: BoxDecoration(
                    color: AppTheme.success.withOpacity(0.1),
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(color: AppTheme.success.withOpacity(0.3)),
                  ),
                  child: Row(children: [
                    Container(width: 6, height: 6, decoration: const BoxDecoration(color: AppTheme.success, shape: BoxShape.circle)),
                    const SizedBox(width: 5),
                    const Text('AI Online', style: TextStyle(color: AppTheme.success, fontSize: 10, fontWeight: FontWeight.bold)),
                  ]),
                ),
                const SizedBox(width: 8),
                IconButton(
                  icon: Icon(
                    themeMode == ThemeMode.dark ? Icons.light_mode_outlined : Icons.dark_mode_outlined,
                    size: 22,
                  ),
                  onPressed: () => ref.read(themeProvider.notifier).toggleTheme(),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _EmptyWalletState extends ConsumerWidget {
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return AppCard(
      padding: const EdgeInsets.symmetric(vertical: 44, horizontal: 24),
      child: Column(
        children: [
          Container(
            width: 72, height: 72,
            decoration: BoxDecoration(
              gradient: LinearGradient(
                colors: [AppTheme.primary.withOpacity(0.15), AppTheme.primary.withOpacity(0.05)],
              ),
              shape: BoxShape.circle,
            ),
            child: Icon(
              Icons.account_balance_wallet_outlined,
              size: 36,
              color: AppTheme.primary.withOpacity(0.6),
            ),
          ),
          const SizedBox(height: 20),
          const Text(
            'No Wallet Connected',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800),
          ),
          const SizedBox(height: 8),
          const Text(
            'Connect a wallet to start trading.\nThe AI bot will begin scanning once a verified wallet is found.',
            textAlign: TextAlign.center,
            style: TextStyle(color: Colors.grey, fontSize: 14, height: 1.6),
          ),
          const SizedBox(height: 28),
          LiquidButton(
            text: 'Connect Wallet',
            icon: Icons.link,
            onPressed: () => ref.read(currentTabProvider.notifier).state = 3,
          ),
        ],
      ),
    );
  }
}

class _PortfolioCard extends ConsumerWidget {
  final dynamic wallet;
  const _PortfolioCard({required this.wallet});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    return Container(
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          colors: [Color(0xFF1A237E), Color(0xFF283593), Color(0xFF3375FF)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: AppTheme.primary.withOpacity(0.4),
            blurRadius: 24,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
            const Text('Total Portfolio', style: TextStyle(color: Colors.white70, fontSize: 14)),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
              decoration: BoxDecoration(
                color: Colors.white.withOpacity(0.15),
                borderRadius: BorderRadius.circular(20),
              ),
              child: Row(children: [
                Container(width: 6, height: 6, decoration: const BoxDecoration(color: Colors.greenAccent, shape: BoxShape.circle)),
                const SizedBox(width: 5),
                Text(wallet.shortAddress, style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.bold)),
              ]),
            ),
          ]),
          const SizedBox(height: 10),
          const Text(
            '\$1,248,392.12',
            style: TextStyle(color: Colors.white, fontSize: 34, fontWeight: FontWeight.w900, letterSpacing: -1),
          ),
          const SizedBox(height: 6),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
            decoration: BoxDecoration(
              color: Colors.white.withOpacity(0.12),
              borderRadius: BorderRadius.circular(8),
            ),
            child: const Text(
              '+\$12,402.20  +1.2% today  🚀',
              style: TextStyle(color: Colors.greenAccent, fontWeight: FontWeight.bold, fontSize: 12),
            ),
          ),
          const SizedBox(height: 24),
          Row(children: [
            Expanded(
              child: LiquidButton(
                text: 'Deposit',
                icon: Icons.add_circle_outline,
                height: 46,
                color: Colors.white,
                onPressed: () => Navigator.of(context).push(
                  MaterialPageRoute(builder: (_) => const DepositScreen()),
                ),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: LiquidButton(
                text: 'Markets',
                icon: Icons.bar_chart,
                height: 46,
                isSecondary: true,
                color: Colors.white,
                onPressed: () => ref.read(currentTabProvider.notifier).state = 1,
              ),
            ),
          ]),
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
        Text(title, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
        if (onSeeAll != null)
          GestureDetector(
            onTap: onSeeAll,
            child: const Text('See All →', style: TextStyle(color: AppTheme.primary, fontWeight: FontWeight.bold, fontSize: 13)),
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
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Row(children: [
            Container(
              width: 40, height: 40,
              decoration: BoxDecoration(
                color: AppTheme.primary.withOpacity(0.1),
                borderRadius: BorderRadius.circular(12),
              ),
              child: const Icon(Icons.bar_chart, color: AppTheme.primary, size: 20),
            ),
            const SizedBox(width: 12),
            Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(pair, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
              const Text('Polymarket · Live', style: TextStyle(fontSize: 11, color: Colors.grey)),
            ]),
          ]),
          Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
            Text(price, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
            Text(change, style: TextStyle(
              color: isUp ? AppTheme.success : AppTheme.error,
              fontSize: 12, fontWeight: FontWeight.bold,
            )),
          ]),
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

  Color get _color => switch (signal) {
    'BUY_YES' => AppTheme.success,
    'BUY_NO'  => AppTheme.error,
    'HOLD'    => AppTheme.warning,
    _         => Colors.grey,
  };

  IconData get _icon => switch (signal) {
    'BUY_YES' => Icons.trending_up,
    'BUY_NO'  => Icons.trending_down,
    'HOLD'    => Icons.pause_circle_outline,
    _         => Icons.block,
  };

  @override
  Widget build(BuildContext context) {
    return AppCard(
      border: Border.all(color: _color.withOpacity(0.2)),
      child: Row(children: [
        Container(
          width: 40, height: 40,
          decoration: BoxDecoration(color: _color.withOpacity(0.1), borderRadius: BorderRadius.circular(10)),
          child: Icon(_icon, color: _color, size: 20),
        ),
        const SizedBox(width: 12),
        Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(child: Text(title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13))),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
              decoration: BoxDecoration(color: _color.withOpacity(0.1), borderRadius: BorderRadius.circular(8)),
              child: Text(signal, style: TextStyle(color: _color, fontSize: 9, fontWeight: FontWeight.w800)),
            ),
          ]),
          const SizedBox(height: 3),
          Text(description, style: const TextStyle(color: Colors.grey, fontSize: 12, height: 1.4), maxLines: 2, overflow: TextOverflow.ellipsis),
        ])),
        const SizedBox(width: 12),
        Column(children: [
          Text('$confidence%', style: TextStyle(color: _color, fontWeight: FontWeight.w800, fontSize: 15)),
          const Text('conf.', style: TextStyle(color: Colors.grey, fontSize: 9)),
        ]),
      ]),
    );
  }
}
