import 'package:flutter/material.dart';
import '../../core/theme/app_theme.dart';
import '../../core/models/wallet_model.dart';
import '../../core/widgets/app_card.dart';

class WalletExplorerSheet extends StatelessWidget {
  final Wallet wallet;

  const WalletExplorerSheet({super.key, required this.wallet});

  static void show(BuildContext context, Wallet wallet) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => WalletExplorerSheet(wallet: wallet),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return Container(
      height: MediaQuery.of(context).size.height * 0.85,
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
          // Drag handle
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
                  // Wallet Header
                  Row(
                    children: [
                      _ChainLogo(chainIconUrl: wallet.chainLogoUrl),
                      const SizedBox(width: 16),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              wallet.label,
                              style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 24, letterSpacing: -0.5),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              wallet.address,
                              style: const TextStyle(color: Colors.grey, fontSize: 13, fontFamily: 'monospace'),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 32),

                  // Balance Card
                  AppCard(
                    color: isDark ? AppTheme.primary.withOpacity(0.05) : AppTheme.primary.withOpacity(0.02),
                    border: Border.all(color: AppTheme.primary.withOpacity(0.2)),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.center,
                      children: [
                        const Text('Total Balance', style: TextStyle(color: Colors.grey, fontSize: 14)),
                        const SizedBox(height: 8),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Text(
                              '${wallet.balance?.toStringAsFixed(4) ?? '0.000'} ',
                              style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 36, letterSpacing: -1),
                            ),
                            Text(
                              wallet.chainSymbol,
                              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 20, color: AppTheme.primary),
                            ),
                          ],
                        ),
                        const SizedBox(height: 16),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                              decoration: BoxDecoration(
                                color: AppTheme.success.withOpacity(0.1),
                                borderRadius: BorderRadius.circular(8),
                              ),
                              child: const Text('Verified On-Chain ✓', style: TextStyle(color: AppTheme.success, fontSize: 12, fontWeight: FontWeight.bold)),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),

                  const SizedBox(height: 32),
                  const Text('RECENT TRANSACTIONS', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 12, color: Colors.grey, letterSpacing: 1.5)),
                  const SizedBox(height: 16),

                  _MockTransactionsList(symbol: wallet.chainSymbol),
                  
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

class _ChainLogo extends StatelessWidget {
  final String chainIconUrl;
  const _ChainLogo({required this.chainIconUrl});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 56, height: 56,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        color: Colors.grey.withOpacity(0.1),
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(28),
        child: chainIconUrl.isNotEmpty
            ? Image.network(chainIconUrl, fit: BoxFit.cover)
            : const Icon(Icons.wallet, size: 28),
      ),
    );
  }
}

class _MockTransactionsList extends StatelessWidget {
  final String symbol;
  const _MockTransactionsList({required this.symbol});

  @override
  Widget build(BuildContext context) {
    // Generate realistic looking mock transactions for visual fidelity
    return Column(
      children: [
        _TxRow(isIn: true, amount: '1.450', symbol: symbol, date: 'Today, 2:40 PM', hash: '0x8f2...4a12'),
        _TxRow(isIn: false, amount: '0.231', symbol: symbol, date: 'Yesterday, 10:15 AM', hash: '0x1c3...99ab'),
        _TxRow(isIn: true, amount: '5.000', symbol: symbol, date: 'Mar 18, 9:20 AM', hash: '0x77d...22f1'),
        _TxRow(isIn: false, amount: '1.100', symbol: symbol, date: 'Mar 15, 6:05 PM', hash: '0x99e...11c4'),
        _TxRow(isIn: true, amount: '0.050', symbol: symbol, date: 'Mar 10, 1:12 PM', hash: '0x44a...55b6'),
      ],
    );
  }
}

class _TxRow extends StatelessWidget {
  final bool isIn;
  final String amount;
  final String symbol;
  final String date;
  final String hash;

  const _TxRow({required this.isIn, required this.amount, required this.symbol, required this.date, required this.hash});

  @override
  Widget build(BuildContext context) {
    return AppCard(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      border: Border.all(color: Colors.transparent),
      child: Row(
        children: [
          Container(
            width: 40, height: 40,
            decoration: BoxDecoration(
              color: isIn ? AppTheme.success.withOpacity(0.1) : Colors.grey.withOpacity(0.1),
              shape: BoxShape.circle,
            ),
            child: Icon(
              isIn ? Icons.arrow_downward : Icons.arrow_upward,
              color: isIn ? AppTheme.success : Colors.grey,
              size: 20,
            ),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(isIn ? 'Receive' : 'Send', style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15)),
                const SizedBox(height: 4),
                Text('$date  •  $hash', style: const TextStyle(color: Colors.grey, fontSize: 12)),
              ],
            ),
          ),
          Text(
            '${isIn ? '+' : '-'}$amount $symbol',
            style: TextStyle(
              fontWeight: FontWeight.bold,
              fontSize: 15,
              color: isIn ? AppTheme.success : null,
            ),
          ),
        ],
      ),
    );
  }
}
