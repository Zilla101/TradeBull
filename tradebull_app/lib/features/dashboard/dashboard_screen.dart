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
    return Scaffold(
      backgroundColor: Colors.transparent, // Relies on AppShell mesh background
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Hero Row
              LayoutBuilder(
                builder: (context, constraints) {
                  final isWide = constraints.maxWidth > 800;
                  return Flex(
                    direction: isWide ? Axis.horizontal : Axis.vertical,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      // Total Vault Value Card
                      Flexible(
                        flex: isWide ? 8 : 1,
                        child: Container(
                          padding: const EdgeInsets.all(24),
                          decoration: BoxDecoration(
                            color: AppTheme.darkSurface.withOpacity(0.6),
                            borderRadius: BorderRadius.circular(16),
                            border: const Border(left: BorderSide(color: AppTheme.primary, width: 3)),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  const Text('TOTAL VAULT VALUE', style: TextStyle(fontSize: 10, fontWeight: FontWeight.bold, letterSpacing: 2, color: Colors.grey)),
                                  Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                                    decoration: BoxDecoration(
                                      color: AppTheme.success.withOpacity(0.1),
                                      border: Border.all(color: AppTheme.success.withOpacity(0.2)),
                                      borderRadius: BorderRadius.circular(20),
                                    ),
                                    child: Row(
                                      mainAxisSize: MainAxisSize.min,
                                      children: [
                                        Container(width: 8, height: 8, decoration: const BoxDecoration(color: AppTheme.success, shape: BoxShape.circle)),
                                        const SizedBox(width: 8),
                                        const Text('Live Neural Link', style: TextStyle(color: AppTheme.success, fontSize: 10, fontWeight: FontWeight.bold, letterSpacing: 1)),
                                      ],
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 12),
                              const Text('\$42,084.12', style: TextStyle(fontSize: 48, fontWeight: FontWeight.w900, height: 1.1, letterSpacing: -1)),
                              const SizedBox(height: 8),
                              Row(
                                children: [
                                  const Icon(Icons.north_east, color: AppTheme.success, size: 20),
                                  const SizedBox(width: 4),
                                  const Text('+12.4%', style: TextStyle(color: AppTheme.success, fontWeight: FontWeight.bold, fontSize: 18)),
                                  const SizedBox(width: 8),
                                  Text('24h delta', style: TextStyle(color: Colors.grey, fontSize: 12)),
                                ],
                              ),
                              const SizedBox(height: 32),
                              const PortfolioChart(), // Injects the FL Chart previously built
                            ],
                          ),
                        ),
                      ),
                      if (isWide) const SizedBox(width: 24) else const SizedBox(height: 24),
                      
                      // Sentinel AI Status
                      Flexible(
                        flex: isWide ? 4 : 1,
                        child: Container(
                          padding: const EdgeInsets.all(24),
                          decoration: BoxDecoration(
                            color: const Color(0xFF22262F).withOpacity(0.8), // surface-container-highest from CSS
                            borderRadius: BorderRadius.circular(16),
                            border: const Border(left: BorderSide(color: AppTheme.success, width: 3)),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  const Text('SENTINEL AI', style: TextStyle(fontWeight: FontWeight.w900, fontSize: 16, letterSpacing: 1)),
                                  Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                                    decoration: BoxDecoration(color: AppTheme.success.withOpacity(0.2), border: Border.all(color: AppTheme.success.withOpacity(0.3)), borderRadius: BorderRadius.circular(4)),
                                    child: const Text('ACTIVE', style: TextStyle(color: AppTheme.success, fontSize: 10, fontWeight: FontWeight.bold)),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 16),
                              const Text('Analyzing 1,204 data streams. Liquidity clusters detected in ETH/USDC pairs. No immediate threats identified.', style: TextStyle(color: Colors.grey, fontSize: 13, height: 1.5)),
                              const SizedBox(height: 24),
                              LiquidButton(
                                text: 'DEEP ANALYSIS',
                                icon: Icons.query_stats,
                                isFullWidth: true,
                                height: 48,
                                onPressed: () {},
                              ),
                              const SizedBox(height: 12),
                              SizedBox(
                                width: double.infinity,
                                height: 48,
                                child: TextButton(
                                  onPressed: () {},
                                  style: TextButton.styleFrom(
                                    backgroundColor: const Color(0xFF161A21),
                                    side: BorderSide(color: Colors.grey.withOpacity(0.2)),
                                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
                                  ),
                                  child: const Text('MANUAL OVERRIDE', style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold, letterSpacing: 1.5, fontSize: 12)),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
                  );
                },
              ),
              
              const SizedBox(height: 24),
              // Middle Row: Active Pairs
              LayoutBuilder(
                builder: (context, constraints) {
                  final isWide = constraints.maxWidth > 600;
                  return Flex(
                    direction: isWide ? Axis.horizontal : Axis.vertical,
                    children: [
                      Flexible(flex: 1, child: _CryptoPairCard('Bitcoin', 'BTC / USD', '\$64,281.90', '+2.45%', AppTheme.success, Icons.currency_bitcoin, const Color(0xFFF7931A), 0.65)),
                      if (isWide) const SizedBox(width: 24) else const SizedBox(height: 16),
                      Flexible(flex: 1, child: _CryptoPairCard('Ethereum', 'ETH / USD', '\$3,452.12', '+5.12%', AppTheme.success, Icons.eco, const Color(0xFF627EEA), 0.42)),
                      if (isWide) const SizedBox(width: 24) else const SizedBox(height: 16),
                      Flexible(flex: 1, child: _CryptoPairCard('Solana', 'SOL / USD', '\$142.88', '-1.04%', AppTheme.error, Icons.flare, AppTheme.success, 0.78)),
                    ],
                  );
                },
              ),

              const SizedBox(height: 24),
              // Bottom Row: Neural Insights
              LayoutBuilder(
                builder: (context, constraints) {
                  final isWide = constraints.maxWidth > 800;
                  return Flex(
                    direction: isWide ? Axis.horizontal : Axis.vertical,
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Flexible(
                        flex: isWide ? 2 : 1,
                        child: Container(
                          padding: const EdgeInsets.all(24),
                          decoration: BoxDecoration(
                            color: AppTheme.darkSurface.withOpacity(0.6),
                            borderRadius: BorderRadius.circular(16),
                          ),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  Row(
                                    children: [
                                      Icon(Icons.psychology, color: Colors.blue[300]),
                                      const SizedBox(width: 8),
                                      const Text('NEURAL INSIGHT', style: TextStyle(fontWeight: FontWeight.bold, letterSpacing: 1.5, fontSize: 12)),
                                    ],
                                  ),
                                  Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                                    decoration: BoxDecoration(border: Border.all(color: Colors.blue.withOpacity(0.3)), borderRadius: BorderRadius.circular(4)),
                                    child: Text('CLUSTER ID: 0992X', style: TextStyle(fontSize: 9, color: Colors.blue[300])),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 16),
                              const Text('Significant volatility cluster forming around \$63.5k BTC level. AI predicts a 74% probability of upward breakout within 4 hours.', style: TextStyle(color: Colors.grey, height: 1.5, fontSize: 13)),
                              const SizedBox(height: 16),
                              Row(
                                children: [
                                  _InsightPill('VOLATILITY +12%'),
                                  const SizedBox(width: 8),
                                  _InsightPill('SENTIMENT: BULLISH'),
                                ],
                              )
                            ],
                          ),
                        ),
                      ),
                      if (isWide) const SizedBox(width: 24) else const SizedBox(height: 24),
                      Flexible(
                        flex: 1,
                        child: _StatCard(Icons.hub, 'Network Load', '92.4', 'MS', 'Sub-orbital latency', AppTheme.primary),
                      ),
                      if (isWide) const SizedBox(width: 24) else const SizedBox(height: 24),
                      Flexible(
                        flex: 1,
                        child: _StatCard(Icons.lock_open, 'Unlocked Yield', '8.42', '%', 'Auto-compounding', AppTheme.success),
                      ),
                    ],
                  );
                },
              ),
              const SizedBox(height: 60),
            ],
          ),
        ),
      ),
    );
  }
}

class _CryptoPairCard extends StatelessWidget {
  final String title, subtitle, price, change;
  final Color changeColor, iconColor;
  final IconData icon;
  final double progress;

  const _CryptoPairCard(this.title, this.subtitle, this.price, this.change, this.changeColor, this.icon, this.iconColor, this.progress);

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: const Color(0xFF161A21),
        borderRadius: BorderRadius.circular(16),
        border: Border(left: BorderSide(color: AppTheme.primary.withOpacity(0.5), width: 3)),
      ),
      child: Column(
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Container(
                    width: 40, height: 40,
                    decoration: BoxDecoration(color: iconColor.withOpacity(0.1), shape: BoxShape.circle),
                    child: Icon(icon, color: iconColor),
                  ),
                  const SizedBox(width: 12),
                  Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(title.toUpperCase(), style: const TextStyle(fontSize: 10, color: Colors.grey, letterSpacing: 1.5)),
                      Text(subtitle, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
                    ],
                  )
                ],
              ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(price, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
                  Text(change, style: TextStyle(color: changeColor, fontSize: 12, fontWeight: FontWeight.bold)),
                ],
              )
            ],
          ),
          const SizedBox(height: 16),
          ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              value: progress,
              backgroundColor: const Color(0xFF22262F),
              valueColor: const AlwaysStoppedAnimation(AppTheme.primary),
              minHeight: 4,
            ),
          ),
        ],
      ),
    );
  }
}

class _StatCard extends StatelessWidget {
  final IconData icon;
  final String title, value, unit, subtitle;
  final Color iconColor;

  const _StatCard(this.icon, this.title, this.value, this.unit, this.subtitle, this.iconColor);

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: const Color(0xFF161A21),
        borderRadius: BorderRadius.circular(16),
        border: Border(left: BorderSide(color: Colors.grey.withOpacity(0.2), width: 2)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, color: iconColor),
          const SizedBox(height: 8),
          Text(title.toUpperCase(), style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 12, letterSpacing: 1.5)),
          const SizedBox(height: 8),
          Row(
            crossAxisAlignment: CrossAxisAlignment.baseline,
            textBaseline: TextBaseline.alphabetic,
            children: [
              Text(value, style: const TextStyle(fontSize: 32, fontWeight: FontWeight.bold)),
              const SizedBox(width: 4),
              Text(unit, style: const TextStyle(fontSize: 12, color: Colors.grey)),
            ],
          ),
          const Spacer(),
          const SizedBox(height: 16),
          Text(subtitle.toUpperCase(), style: const TextStyle(fontSize: 10, color: Colors.grey, letterSpacing: 1)),
        ],
      ),
    );
  }
}

class _InsightPill extends StatelessWidget {
  final String text;
  const _InsightPill(this.text);
  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(color: const Color(0xFF22262F), borderRadius: BorderRadius.circular(4)),
      child: Text(text, style: TextStyle(fontSize: 9, color: Colors.white.withOpacity(0.6), letterSpacing: 1)),
    );
  }
}
