import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/app_button.dart';
import '../../core/services/wallet_chain_detector.dart';
import '../dashboard/dashboard_screen.dart' show walletAddressProvider;

class WalletScreen extends ConsumerStatefulWidget {
  const WalletScreen({super.key});

  @override
  ConsumerState<WalletScreen> createState() => _WalletScreenState();
}

class _WalletScreenState extends ConsumerState<WalletScreen> {
  final _addressController = TextEditingController();
  String? _connectedAddress;
  bool _isConnecting = false;
  ChainInfo? _detectedChain;

  final List<Map<String, dynamic>> _supportedChains = [
    {'name': 'Ethereum', 'symbol': 'ETH', 'icon': '⟠', 'color': Color(0xFF627EEA)},
    {'name': 'Polygon', 'symbol': 'MATIC', 'icon': '⬡', 'color': Color(0xFF8247E5)},
    {'name': 'Binance Smart Chain', 'symbol': 'BNB', 'icon': '◈', 'color': Color(0xFFF0B90B)},
    {'name': 'Solana', 'symbol': 'SOL', 'icon': '◎', 'color': Color(0xFF9945FF)},
    {'name': 'Arbitrum', 'symbol': 'ARB', 'icon': '△', 'color': Color(0xFF28A0F0)},
    {'name': 'Base', 'symbol': 'BASE', 'icon': '⬤', 'color': Color(0xFF0052FF)},
  ];

  String? _selectedChain;

  @override
  void initState() {
    super.initState();
    _selectedChain = _supportedChains.first['name'] as String;
  }

  void _onAddressChanged(String value) {
    if (value.trim().length > 10) {
      final detected = WalletChainDetector.detect(value.trim());
      setState(() => _detectedChain = detected);
    } else {
      setState(() => _detectedChain = null);
    }
  }

  void _connectWallet() async {
    if (_addressController.text.trim().isEmpty) return;
    setState(() => _isConnecting = true);
    await Future.delayed(const Duration(seconds: 1)); // Simulate connection
    final address = _addressController.text.trim();
    setState(() {
      _connectedAddress = address;
      _isConnecting = false;
    });
    // Share address globally so Dashboard and AI scanner see it
    ref.read(walletAddressProvider.notifier).state = address;
  }

  void _disconnectWallet() {
    setState(() {
      _connectedAddress = null;
      _addressController.clear();
    });
    ref.read(walletAddressProvider.notifier).state = null;
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        backgroundColor: theme.scaffoldBackgroundColor,
        elevation: 0,
        title: const Text('Wallet', style: TextStyle(fontWeight: FontWeight.bold)),
        centerTitle: false,
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (_connectedAddress != null) ...[
                _ConnectedWalletCard(address: _connectedAddress!, onDisconnect: _disconnectWallet),
                const SizedBox(height: 24),
                const Text(
                  'PERMISSIONS',
                  style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
                ),
                const SizedBox(height: 12),
                _PermissionItem(
                  icon: Icons.visibility_outlined,
                  title: 'Read Portfolio',
                  description: 'View balances and positions',
                  enabled: true,
                  locked: false,
                ),
                const SizedBox(height: 8),
                _PermissionItem(
                  icon: Icons.swap_horiz,
                  title: 'Execute Trades',
                  description: 'Buy / Sell on Polymarket',
                  enabled: true,
                  locked: false,
                ),
                const SizedBox(height: 8),
                _PermissionItem(
                  icon: Icons.lock_outlined,
                  title: 'Withdrawals',
                  description: 'Requires manual approval — AI cannot withdraw',
                  enabled: false,
                  locked: true,
                ),
                const SizedBox(height: 32),
                AppCard(
                  padding: const EdgeInsets.all(16),
                  border: Border.all(color: Colors.amber.withOpacity(0.3)),
                  child: Row(
                    children: const [
                      Icon(Icons.shield_outlined, color: Colors.amber, size: 20),
                      SizedBox(width: 12),
                      Expanded(
                        child: Text(
                          'The AI bot will NEVER have withdrawal permissions. Only you can initiate withdrawals.',
                          style: TextStyle(fontSize: 13),
                        ),
                      ),
                    ],
                  ),
                ),
              ] else ...[
                AppCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text('Connect Wallet', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                      const SizedBox(height: 4),
                      const Text(
                        'Connect your wallet to share it with the TradeBull AI for read-only trading access.',
                        style: TextStyle(color: Colors.grey, fontSize: 14),
                      ),
                      const SizedBox(height: 20),
                      TextField(
                        controller: _addressController,
                        decoration: InputDecoration(
                          hintText: '0x... or Solana address',
                          prefixIcon: const Icon(Icons.account_balance_wallet_outlined),
                          filled: true,
                          fillColor: theme.brightness == Brightness.dark
                              ? Colors.white.withOpacity(0.05)
                              : Colors.black.withOpacity(0.03),
                          border: OutlineInputBorder(
                            borderRadius: BorderRadius.circular(12),
                            borderSide: BorderSide.none,
                          ),
                        ),
                      ),
                      const SizedBox(height: 16),
                      AppButton(
                        text: _isConnecting ? 'Connecting...' : 'Connect Wallet',
                        icon: Icons.link,
                        isFullWidth: true,
                        onPressed: _connectWallet,
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 24),
                const Text(
                  'SUPPORTED BLOCKCHAINS',
                  style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
                ),
                const SizedBox(height: 12),
                ..._supportedChains.map((chain) => _ChainItem(chain: chain, isSelected: _selectedChain == chain['name'])).toList(),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _ConnectedWalletCard extends StatelessWidget {
  final String address;
  final VoidCallback onDisconnect;

  const _ConnectedWalletCard({required this.address, required this.onDisconnect});

  @override
  Widget build(BuildContext context) {
    final short = '${address.substring(0, 6)}...${address.substring(address.length - 4)}';
    return AppCard(
      border: Border.all(color: AppTheme.success.withOpacity(0.3)),
      child: Row(
        children: [
          CircleAvatar(
            backgroundColor: AppTheme.success.withOpacity(0.1),
            child: const Icon(Icons.check, color: AppTheme.success, size: 20),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Wallet Connected', style: TextStyle(fontWeight: FontWeight.bold, color: AppTheme.success)),
                const SizedBox(height: 2),
                GestureDetector(
                  onTap: () => Clipboard.setData(ClipboardData(text: address)),
                  child: Row(
                    children: [
                      Text(short, style: const TextStyle(fontSize: 13, color: Colors.grey)),
                      const SizedBox(width: 4),
                      const Icon(Icons.copy, size: 12, color: Colors.grey),
                    ],
                  ),
                ),
              ],
            ),
          ),
          TextButton(
            onPressed: onDisconnect,
            child: const Text('Disconnect', style: TextStyle(color: Colors.red, fontSize: 13)),
          ),
        ],
      ),
    );
  }
}

class _PermissionItem extends StatelessWidget {
  final IconData icon;
  final String title;
  final String description;
  final bool enabled;
  final bool locked;

  const _PermissionItem({
    required this.icon,
    required this.title,
    required this.description,
    required this.enabled,
    required this.locked,
  });

  @override
  Widget build(BuildContext context) {
    return AppCard(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      child: Row(
        children: [
          Icon(icon, size: 20, color: locked ? Colors.grey : AppTheme.primary),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: const TextStyle(fontWeight: FontWeight.w600)),
                Text(description, style: const TextStyle(fontSize: 12, color: Colors.grey)),
              ],
            ),
          ),
          if (locked)
            const Icon(Icons.lock, size: 16, color: Colors.grey)
          else
            Container(
              width: 50,
              height: 28,
              decoration: BoxDecoration(
                color: enabled ? AppTheme.primary : Colors.grey.withOpacity(0.3),
                borderRadius: BorderRadius.circular(14),
              ),
              child: Align(
                alignment: enabled ? Alignment.centerRight : Alignment.centerLeft,
                child: Container(
                  width: 24, height: 24,
                  margin: const EdgeInsets.all(2),
                  decoration: const BoxDecoration(color: Colors.white, shape: BoxShape.circle),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _ChainItem extends StatelessWidget {
  final Map<String, dynamic> chain;
  final bool isSelected;

  const _ChainItem({required this.chain, required this.isSelected});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8.0),
      child: AppCard(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        border: isSelected ? Border.all(color: AppTheme.primary, width: 1.5) : null,
        child: Row(
          children: [
            Container(
              width: 36,
              height: 36,
              decoration: BoxDecoration(
                color: (chain['color'] as Color).withOpacity(0.1),
                shape: BoxShape.circle,
              ),
              child: Center(
                child: Text(chain['icon'] as String, style: TextStyle(color: chain['color'] as Color, fontSize: 18)),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(chain['name'] as String, style: const TextStyle(fontWeight: FontWeight.w600)),
                  Text(chain['symbol'] as String, style: const TextStyle(fontSize: 12, color: Colors.grey)),
                ],
              ),
            ),
            if (isSelected) const Icon(Icons.check_circle, color: AppTheme.primary, size: 20),
          ],
        ),
      ),
    );
  }
}
