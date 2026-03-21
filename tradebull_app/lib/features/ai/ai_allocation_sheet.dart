import 'package:flutter/material.dart';
import '../../core/theme/app_theme.dart';
import '../../core/models/wallet_model.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/liquid_button.dart';

class AIAllocationSheet extends StatefulWidget {
  final Wallet wallet;

  const AIAllocationSheet({super.key, required this.wallet});

  static void show(BuildContext context, Wallet wallet) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => AIAllocationSheet(wallet: wallet),
    );
  }

  @override
  State<AIAllocationSheet> createState() => _AIAllocationSheetState();
}

class _AIAllocationSheetState extends State<AIAllocationSheet> {
  double _percent = 0.25;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;
    final totalBalance = widget.wallet.balance ?? 0.0;
    final allocateAmount = totalBalance * _percent;

    return Container(
      height: MediaQuery.of(context).size.height * 0.70,
      decoration: BoxDecoration(
        color: isDark ? AppTheme.darkSurface : AppTheme.lightSurface,
        borderRadius: const BorderRadius.vertical(top: Radius.circular(32)),
        border: Border(
          top: BorderSide(
            color: isDark ? Colors.white.withOpacity(0.1) : Colors.black.withOpacity(0.05),
          ),
        ),
      ),
      child: Column(
        children: [
          Container(
            margin: const EdgeInsets.only(top: 12, bottom: 20),
            width: 48,
            height: 5,
            decoration: BoxDecoration(
              color: Colors.grey.withOpacity(0.3),
              borderRadius: BorderRadius.circular(10),
            ),
          ),
          
          Expanded(
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Container(
                        width: 48, height: 48,
                        decoration: BoxDecoration(
                          color: AppTheme.success.withOpacity(0.15),
                          shape: BoxShape.circle,
                        ),
                        child: const Icon(Icons.auto_awesome, color: AppTheme.success, size: 24),
                      ),
                      const SizedBox(width: 16),
                      const Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('AI Auto-Trade', style: TextStyle(fontWeight: FontWeight.w900, fontSize: 24, letterSpacing: -0.5)),
                            Text('Autonomous Polymarket Bot', style: TextStyle(color: Colors.grey, fontSize: 13)),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 32),

                  const Text('SELECT ALLOCATION', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 11, color: Colors.grey, letterSpacing: 1.5)),
                  const SizedBox(height: 16),

                  AppCard(
                    padding: const EdgeInsets.all(24),
                    child: Column(
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text('${(_percent * 100).toInt()}%', style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 32)),
                            Column(
                              crossAxisAlignment: CrossAxisAlignment.end,
                              children: [
                                Text('${allocateAmount.toStringAsFixed(2)} ${widget.wallet.chainSymbol}', style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 18, color: AppTheme.primary)),
                                const Text('Total Allocation', style: TextStyle(color: Colors.grey, fontSize: 11)),
                              ],
                            ),
                          ],
                        ),
                        const SizedBox(height: 24),
                        SliderTheme(
                          data: SliderTheme.of(context).copyWith(
                            activeTrackColor: AppTheme.primary,
                            inactiveTrackColor: Colors.grey.withOpacity(0.2),
                            thumbColor: Colors.white,
                            overlayColor: AppTheme.primary.withOpacity(0.2),
                            trackHeight: 8,
                          ),
                          child: Slider(
                            value: _percent,
                            min: 0.05,
                            max: 1.0,
                            divisions: 19,
                            onChanged: (val) => setState(() => _percent = val),
                          ),
                        ),
                        const SizedBox(height: 8),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: const [
                            Text('5%', style: TextStyle(color: Colors.grey, fontSize: 12)),
                            Text('100%', style: TextStyle(color: Colors.grey, fontSize: 12)),
                          ],
                        ),
                      ],
                    ),
                  ),

                  const SizedBox(height: 24),
                  const Text('RISK PARAMETERS', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 11, color: Colors.grey, letterSpacing: 1.5)),
                  const SizedBox(height: 12),
                  _RiskRow(title: 'Max Drawdown', value: '15%'),
                  _RiskRow(title: 'Max Concurrent Positions', value: '5 Trades'),
                  _RiskRow(title: 'Bear Guard', value: 'Active'),

                  const SizedBox(height: 40),
                  LiquidButton(
                    text: 'START AI TRADING ASAP',
                    icon: Icons.rocket_launch,
                    height: 56,
                    color: AppTheme.success,
                    onPressed: () {
                      Navigator.of(context).pop();
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(
                          backgroundColor: AppTheme.success,
                          content: Row(
                            children: const [
                              Icon(Icons.check_circle, color: Colors.white),
                              SizedBox(width: 12),
                              Text('AI Trading Initialized successfully!', style: TextStyle(fontWeight: FontWeight.bold)),
                            ],
                          ),
                        ),
                      );
                    },
                  ),
                  const SizedBox(height: 40),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _RiskRow extends StatelessWidget {
  final String title;
  final String value;
  const _RiskRow({required this.title, required this.value});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(title, style: const TextStyle(fontWeight: FontWeight.w600, color: Colors.grey)),
          Text(value, style: const TextStyle(fontWeight: FontWeight.bold)),
        ],
      ),
    );
  }
}
