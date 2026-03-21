import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/app_theme.dart';
import '../../core/models/wallet_model.dart';
import '../../core/providers/wallet_list_provider.dart';
import '../../core/services/wallet_chain_detector.dart';
import '../../core/widgets/liquid_button.dart';
import '../../core/widgets/app_card.dart';
import 'wallet_explorer_sheet.dart';

class WalletScreen extends ConsumerStatefulWidget {
  const WalletScreen({super.key});

  @override
  ConsumerState<WalletScreen> createState() => _WalletScreenState();
}

class _WalletScreenState extends ConsumerState<WalletScreen> {
  final _addressController = TextEditingController();
  final _labelController = TextEditingController();
  bool _isAdding = false;
  ChainInfo? _detectedChain;

  @override
  void dispose() {
    _addressController.dispose();
    _labelController.dispose();
    super.dispose();
  }

  void _onAddressChanged(String v) {
    if (v.trim().length > 10) {
      setState(() => _detectedChain = WalletChainDetector.detect(v.trim()));
    } else {
      setState(() => _detectedChain = null);
    }
  }

  Future<void> _addWallet() async {
    final address = _addressController.text.trim();
    if (address.isEmpty) return;
    setState(() => _isAdding = true);

    final result = await ref.read(walletListProvider.notifier).addWallet(
      address: address,
      label: _labelController.text.trim().isEmpty ? null : _labelController.text.trim(),
    );

    setState(() => _isAdding = false);

    if (!mounted) return;
    if (result == AddWalletResult.added) {
      _addressController.clear();
      _labelController.clear();
      setState(() => _detectedChain = null);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: const Text('Wallet added! Verifying on-chain...'),
          backgroundColor: AppTheme.success,
          behavior: SnackBarBehavior.floating,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        ),
      );
    } else if (result == AddWalletResult.duplicate) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: const Text('This wallet is already connected'),
          backgroundColor: AppTheme.warning,
          behavior: SnackBarBehavior.floating,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        ),
      );
    } else {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: const Text('Invalid wallet address — check the format'),
          backgroundColor: AppTheme.error,
          behavior: SnackBarBehavior.floating,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final wallets = ref.watch(walletListProvider);
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Wallets'),
        actions: [
          if (wallets.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(right: 16),
              child: Center(
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(
                    color: AppTheme.primary.withOpacity(0.12),
                    borderRadius: BorderRadius.circular(20),
                  ),
                  child: Text(
                    '${wallets.length} connected',
                    style: const TextStyle(
                      color: AppTheme.primary,
                      fontSize: 12,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Add wallet card
            _AddWalletCard(
              addressController: _addressController,
              labelController: _labelController,
              detectedChain: _detectedChain,
              isAdding: _isAdding,
              onAddressChanged: _onAddressChanged,
              onAdd: _addWallet,
            ),

            if (wallets.isNotEmpty) ...[
              const SizedBox(height: 32),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'CONNECTED WALLETS',
                    style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
                  ),
                  Text('${wallets.length} wallet${wallets.length > 1 ? 's' : ''}',
                    style: const TextStyle(color: Colors.grey, fontSize: 12)),
                ],
              ),
              const SizedBox(height: 12),
              ...wallets.map((w) => Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: _WalletCard(
                  wallet: w,
                  onSetPrimary: () => ref.read(walletListProvider.notifier).setPrimary(w.id),
                  onRemove: () => _confirmRemove(w),
                ),
              )).toList(),

              const SizedBox(height: 24),
              // AI permissions info
              AppCard(
                border: Border.all(color: Colors.amber.withOpacity(0.35)),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: const [
                    Row(children: [
                      Icon(Icons.smart_toy_outlined, size: 18, color: Colors.amber),
                      SizedBox(width: 8),
                      Text('AI Bot Permissions', style: TextStyle(fontWeight: FontWeight.bold)),
                    ]),
                    SizedBox(height: 10),
                    _PermRow(icon: Icons.check_circle_outline, color: AppTheme.success, text: 'Read wallet balance & positions'),
                    SizedBox(height: 6),
                    _PermRow(icon: Icons.check_circle_outline, color: AppTheme.success, text: 'Execute BUY YES / BUY NO trades 24/7'),
                    SizedBox(height: 6),
                    _PermRow(icon: Icons.cancel_outlined, color: AppTheme.error, text: 'Withdrawals — BLOCKED. Human approval only'),
                  ],
                ),
              ),
            ] else ...[
              const SizedBox(height: 40),
              _EmptyWalletsState(),
            ],
          ],
        ),
      ),
    );
  }

  void _confirmRemove(Wallet w) {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: const Text('Remove Wallet?'),
        content: Text('Remove "${w.label}" (${w.shortAddress})?'),
        actions: [
          TextButton(onPressed: Navigator.of(ctx).pop, child: const Text('Cancel')),
          TextButton(
            onPressed: () {
              ref.read(walletListProvider.notifier).removeWallet(w.id);
              Navigator.of(ctx).pop();
            },
            child: const Text('Remove', style: TextStyle(color: AppTheme.error)),
          ),
        ],
      ),
    );
  }
}

class _AddWalletCard extends StatelessWidget {
  final TextEditingController addressController;
  final TextEditingController labelController;
  final ChainInfo? detectedChain;
  final bool isAdding;
  final ValueChanged<String> onAddressChanged;
  final VoidCallback onAdd;

  const _AddWalletCard({
    required this.addressController,
    required this.labelController,
    required this.detectedChain,
    required this.isAdding,
    required this.onAddressChanged,
    required this.onAdd,
  });

  @override
  Widget build(BuildContext context) {
    return AppCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(children: [
            const Icon(Icons.add_circle_outline, color: AppTheme.primary, size: 20),
            const SizedBox(width: 8),
            const Text('Add Wallet', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
          ]),
          const SizedBox(height: 4),
          const Text(
            'Paste any wallet address. We auto-detect the blockchain and verify it on-chain.',
            style: TextStyle(color: Colors.grey, fontSize: 13, height: 1.4),
          ),
          const SizedBox(height: 20),

          // Address field
          TextField(
            controller: addressController,
            onChanged: onAddressChanged,
            decoration: InputDecoration(
              hintText: '0x... • SOL... • bc1... • addr1...',
              prefixIcon: detectedChain != null
                  ? Padding(
                      padding: const EdgeInsets.all(8),
                      child: _ChainLogoWidget(chain: detectedChain!),
                    )
                  : const Icon(Icons.account_balance_wallet_outlined, size: 20),
              suffixIcon: detectedChain != null
                  ? Container(
                      margin: const EdgeInsets.symmetric(vertical: 8, horizontal: 8),
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                      decoration: BoxDecoration(
                        color: Color(detectedChain!.colorHex).withOpacity(0.15),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Text(
                        detectedChain!.name.split('/').first.trim(),
                        style: TextStyle(
                          color: Color(detectedChain!.colorHex),
                          fontSize: 11,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    )
                  : null,
            ),
          ),
          const SizedBox(height: 12),

          // Optional label
          TextField(
            controller: labelController,
            decoration: const InputDecoration(
              hintText: 'Label (optional — e.g. "Main Trading Wallet")',
              prefixIcon: Icon(Icons.label_outline, size: 20),
            ),
          ),
          const SizedBox(height: 16),

          LiquidButton(
            text: isAdding ? 'Verifying on-chain...' : 'Add & Verify Wallet',
            icon: isAdding ? null : Icons.verified_outlined,
            isFullWidth: true,
            onPressed: isAdding ? null : onAdd,
          ),
        ],
      ),
    );
  }
}

class _WalletCard extends StatelessWidget {
  final Wallet wallet;
  final VoidCallback onSetPrimary;
  final VoidCallback onRemove;

  const _WalletCard({
    required this.wallet,
    required this.onSetPrimary,
    required this.onRemove,
  });

  @override
  Widget build(BuildContext context) {
    final chainColor = WalletChainDetector.detect(wallet.address).colorHex;

    return AppCard(
      onTap: wallet.isVerified ? () => WalletExplorerSheet.show(context, wallet) : null,
      border: wallet.isPrimary
          ? Border.all(color: AppTheme.primary, width: 1.5)
          : null,
      child: Row(
        children: [
          // Chain logo
          _ChainLogoWidget(
            chain: ChainInfo(
              name: wallet.chainName,
              symbol: wallet.chainSymbol,
              icon: '',
              colorHex: chainColor,
            ),
          ),
          const SizedBox(width: 12),

          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(children: [
                  Expanded(
                    child: Text(
                      wallet.label,
                      style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                  if (wallet.isPrimary) ...[
                    const SizedBox(width: 6),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                      decoration: BoxDecoration(
                        color: AppTheme.primary.withOpacity(0.12),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: const Text('PRIMARY', style: TextStyle(color: AppTheme.primary, fontSize: 9, fontWeight: FontWeight.w800)),
                    ),
                  ],
                ]),
                const SizedBox(height: 3),
                GestureDetector(
                  onTap: () => Clipboard.setData(ClipboardData(text: wallet.address)),
                  child: Row(children: [
                    Text(wallet.shortAddress, style: const TextStyle(color: Colors.grey, fontSize: 12, fontFamily: 'monospace')),
                    const SizedBox(width: 4),
                    const Icon(Icons.copy, size: 11, color: Colors.grey),
                  ]),
                ),
                const SizedBox(height: 4),
                Row(children: [
                  // Chain badge
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                    decoration: BoxDecoration(
                      color: Color(chainColor).withOpacity(0.1),
                      borderRadius: BorderRadius.circular(6),
                    ),
                    child: Text(
                      wallet.chainName.split('/').first.trim(),
                      style: TextStyle(color: Color(chainColor), fontSize: 10, fontWeight: FontWeight.bold),
                    ),
                  ),
                  const SizedBox(width: 8),
                  // Verification badge
                  if (wallet.isVerified)
                    Row(children: const [
                      Icon(Icons.verified, color: AppTheme.success, size: 14),
                      SizedBox(width: 3),
                      Text('Verified', style: TextStyle(color: AppTheme.success, fontSize: 11, fontWeight: FontWeight.bold)),
                    ])
                  else
                    Row(children: const [
                      SizedBox(
                        width: 10, height: 10,
                        child: CircularProgressIndicator(strokeWidth: 1.5, color: Colors.grey),
                      ),
                      SizedBox(width: 4),
                      Text('Verifying...', style: TextStyle(color: Colors.grey, fontSize: 11)),
                    ]),
                  if (wallet.balance != null) ...[
                    const SizedBox(width: 8),
                    Text(
                      '${wallet.balance!.toStringAsFixed(4)} ${wallet.chainSymbol}',
                      style: const TextStyle(color: Colors.grey, fontSize: 11),
                    ),
                  ],
                ]),
              ],
            ),
          ),

          PopupMenuButton<String>(
            icon: const Icon(Icons.more_vert, size: 20, color: Colors.grey),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
            onSelected: (val) {
              if (val == 'primary') onSetPrimary();
              if (val == 'remove') onRemove();
            },
            itemBuilder: (_) => [
              if (!wallet.isPrimary)
                const PopupMenuItem(value: 'primary', child: Row(children: [
                  Icon(Icons.star_outline, size: 18),
                  SizedBox(width: 8),
                  Text('Set as Primary'),
                ])),
              const PopupMenuItem(value: 'remove', child: Row(children: [
                Icon(Icons.delete_outline, size: 18, color: Colors.red),
                SizedBox(width: 8),
                Text('Remove', style: TextStyle(color: Colors.red)),
              ])),
            ],
          ),
        ],
      ),
    );
  }
}

class _ChainLogoWidget extends StatelessWidget {
  final ChainInfo chain;
  const _ChainLogoWidget({required this.chain});

  @override
  Widget build(BuildContext context) {
    final cmcIds = {
      'BTC': '1', 'ETH': '1027', 'SOL': '5426', 'MATIC': '3890',
      'POL': '3890', 'BNB': '1839', 'AVAX': '5805', 'DOT': '6636',
      'ADA': '2010', 'ATOM': '3794', 'ARB': '11841',
    };
    final id = cmcIds[chain.symbol.toUpperCase()];
    final url = id != null
        ? 'https://s2.coinmarketcap.com/static/img/coins/64x64/$id.png'
        : null;

    return Container(
      width: 36, height: 36,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        color: Color(chain.colorHex).withOpacity(0.1),
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(18),
        child: url != null
            ? Image.network(
                url,
                width: 36, height: 36,
                fit: BoxFit.cover,
                errorBuilder: (_, __, ___) => Center(
                  child: Text(chain.icon, style: TextStyle(color: Color(chain.colorHex), fontSize: 18)),
                ),
              )
            : Center(
                child: Text(chain.symbol[0], style: TextStyle(color: Color(chain.colorHex), fontWeight: FontWeight.bold)),
              ),
      ),
    );
  }
}

class _PermRow extends StatelessWidget {
  final IconData icon;
  final Color color;
  final String text;
  const _PermRow({required this.icon, required this.color, required this.text});

  @override
  Widget build(BuildContext context) => Row(children: [
    Icon(icon, size: 16, color: color),
    const SizedBox(width: 8),
    Expanded(child: Text(text, style: const TextStyle(fontSize: 13))),
  ]);
}

class _EmptyWalletsState extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Icon(Icons.account_balance_wallet_outlined,
            size: 64, color: Colors.grey.withOpacity(0.3)),
        const SizedBox(height: 16),
        const Text('No wallets connected yet',
            style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
        const SizedBox(height: 6),
        const Text(
          'Add a wallet above to start trading.\nSupports BTC, ETH, SOL, MATIC, BNB, AVAX, and more.',
          textAlign: TextAlign.center,
          style: TextStyle(color: Colors.grey, height: 1.5),
        ),
      ],
    );
  }
}
