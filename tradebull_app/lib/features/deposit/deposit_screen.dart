import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/app_button.dart';
import '../../core/widgets/liquid_button.dart';
import '../../core/widgets/market_chart.dart';
import '../../core/services/coinmarketcap_service.dart';

class DepositScreen extends ConsumerStatefulWidget {
  const DepositScreen({super.key});

  @override
  ConsumerState<DepositScreen> createState() => _DepositScreenState();
}

class _DepositScreenState extends ConsumerState<DepositScreen>
    with SingleTickerProviderStateMixin {
  late TabController _tabController;
  String _selectedCrypto = 'BTC';
  String _selectedNetwork = 'Bitcoin';
  final _amountController = TextEditingController();

  final List<Map<String, dynamic>> _cryptos = [
    {'symbol': 'BTC', 'name': 'Bitcoin', 'network': 'Bitcoin', 'color': Color(0xFFF7931A), 'icon': '₿'},
    {'symbol': 'ETH', 'name': 'Ethereum', 'network': 'Ethereum (ERC-20)', 'color': Color(0xFF627EEA), 'icon': '⟠'},
    {'symbol': 'SOL', 'name': 'Solana', 'network': 'Solana', 'color': Color(0xFF9945FF), 'icon': '◎'},
    {'symbol': 'MATIC', 'name': 'Polygon', 'network': 'Polygon (MATIC)', 'color': Color(0xFF8247E5), 'icon': '⬡'},
    {'symbol': 'BNB', 'name': 'BNB', 'network': 'BNB Chain (BEP-20)', 'color': Color(0xFFF0B90B), 'icon': '◈'},
    {'symbol': 'USDC', 'name': 'USD Coin', 'network': 'Ethereum / Polygon', 'color': Color(0xFF2775CA), 'icon': '\$'},
    {'symbol': 'USDT', 'name': 'Tether', 'network': 'Multiple Networks', 'color': Color(0xFF26A17B), 'icon': '₮'},
  ];

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 2, vsync: this);
  }

  @override
  void dispose() {
    _tabController.dispose();
    _amountController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        backgroundColor: theme.scaffoldBackgroundColor,
        elevation: 0,
        title: const Text('Deposit', style: TextStyle(fontWeight: FontWeight.bold)),
        centerTitle: false,
        bottom: TabBar(
          controller: _tabController,
          labelColor: AppTheme.primary,
          unselectedLabelColor: Colors.grey,
          indicatorColor: AppTheme.primary,
          tabs: const [
            Tab(text: 'Crypto'),
            Tab(text: 'Cash / Fiat'),
          ],
        ),
      ),
      body: SafeArea(
        child: TabBarView(
          controller: _tabController,
          children: [
            _CryptoDepositTab(cryptos: _cryptos),
            const _FiatDepositTab(),
          ],
        ),
      ),
    );
  }
}

class _CryptoDepositTab extends StatefulWidget {
  final List<Map<String, dynamic>> cryptos;
  const _CryptoDepositTab({required this.cryptos});

  @override
  State<_CryptoDepositTab> createState() => _CryptoDepositTabState();
}

class _CryptoDepositTabState extends State<_CryptoDepositTab> {
  int _selectedIndex = 0;

  // Mock deposit address (would be real wallet address from backend in production)
  static const String _mockDepositAddress = '0x742d35Cc6634C0532925a3b8D4C9f5Ba1234abcd';

  @override
  Widget build(BuildContext context) {
    final selected = widget.cryptos[_selectedIndex];

    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'SELECT ASSET',
            style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
          ),
          const SizedBox(height: 12),

          // Crypto selector strip
          SizedBox(
            height: 64,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: widget.cryptos.length,
              separatorBuilder: (_, __) => const SizedBox(width: 8),
              itemBuilder: (ctx, i) {
                final c = widget.cryptos[i];
                final isSelected = _selectedIndex == i;
                return GestureDetector(
                  onTap: () => setState(() => _selectedIndex = i),
                  child: AnimatedContainer(
                    duration: const Duration(milliseconds: 200),
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                    decoration: BoxDecoration(
                      color: isSelected
                          ? (c['color'] as Color).withOpacity(0.15)
                          : Colors.transparent,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(
                        color: isSelected ? c['color'] as Color : Colors.grey.withOpacity(0.3),
                        width: 1.5,
                      ),
                    ),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Text(
                          c['icon'] as String,
                          style: TextStyle(fontSize: 18, color: c['color'] as Color),
                        ),
                        Text(
                          c['symbol'] as String,
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.bold,
                            color: isSelected ? c['color'] as Color : Colors.grey,
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              },
            ),
          ),

          const SizedBox(height: 24),

          AppCard(
            border: Border.all(color: (selected['color'] as Color).withOpacity(0.3)),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    CircleAvatar(
                      radius: 20,
                      backgroundColor: (selected['color'] as Color).withOpacity(0.1),
                      child: Text(selected['icon'] as String,
                          style: TextStyle(fontSize: 20, color: selected['color'] as Color)),
                    ),
                    const SizedBox(width: 12),
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(selected['name'] as String,
                            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
                        Text(selected['network'] as String,
                            style: const TextStyle(color: Colors.grey, fontSize: 12)),
                      ],
                    ),
                  ],
                ),
                const SizedBox(height: 20),

                const Text('Deposit Address', style: TextStyle(color: Colors.grey, fontSize: 12)),
                const SizedBox(height: 6),
                GestureDetector(
                  onTap: () {
                    Clipboard.setData(const ClipboardData(text: _mockDepositAddress));
                    ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(content: Text('Address copied!'), duration: Duration(seconds: 2)),
                    );
                  },
                  child: Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: Colors.grey.withOpacity(0.08),
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(color: Colors.grey.withOpacity(0.15)),
                    ),
                    child: Row(
                      children: [
                        Expanded(
                          child: Text(
                            _mockDepositAddress,
                            style: const TextStyle(fontFamily: 'monospace', fontSize: 12),
                          ),
                        ),
                        const SizedBox(width: 8),
                        const Icon(Icons.copy, size: 16, color: Colors.grey),
                      ],
                    ),
                  ),
                ),

                const SizedBox(height: 16),
                AppCard(
                  padding: const EdgeInsets.all(12),
                  border: Border.all(color: Colors.amber.withOpacity(0.4)),
                  child: Row(
                    children: const [
                      Icon(Icons.info_outline, color: Colors.amber, size: 16),
                      SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'Only send the correct asset to this address. Wrong sends are irreversible.',
                          style: TextStyle(fontSize: 12),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),

          const SizedBox(height: 24),
          AppButton(
            text: 'I\'ve sent the deposit',
            icon: Icons.check_circle_outline,
            isFullWidth: true,
            isSecondary: true,
            onPressed: () {},
          ),
        ],
      ),
    );
  }
}

class _FiatDepositTab extends StatelessWidget {
  const _FiatDepositTab();

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'INSTANT DEPOSIT',
            style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
          ),
          const SizedBox(height: 16),
          
          LiquidButton(
            text: 'Pay with Apple Pay',
            icon: Icons.apple,
            height: 64,
            isFullWidth: true,
            color: Colors.white,
            onPressed: () {},
          ),
          const SizedBox(height: 12),
          
          LiquidButton(
            text: 'Pay with Google Pay',
            icon: Icons.payment,
            height: 64,
            isFullWidth: true,
            color: AppTheme.lightBackground,
            onPressed: () {},
          ),
          const SizedBox(height: 12),
          
          LiquidButton(
            text: 'Credit / Debit Card (Visa, MC, Verve)',
            icon: Icons.credit_card,
            height: 64,
            isSecondary: true,
            isFullWidth: true,
            onPressed: () {},
          ),
          
          const SizedBox(height: 32),
          const Text(
            'OTHER METHODS',
            style: TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5),
          ),
          const SizedBox(height: 16),
          
          _AltMethodBox(icon: Icons.account_balance, title: 'Bank Transfer', subtitle: 'Wire / SEPA (1-3 days)'),
          const SizedBox(height: 12),
          _AltMethodBox(icon: Icons.paypal, title: 'PayPal', subtitle: 'Instant Transfer'),
          const SizedBox(height: 12),
          _AltMethodBox(icon: Icons.phone_android, title: 'Mobile Money', subtitle: 'M-Pesa, MTN, etc.'),

          const SizedBox(height: 32),
          AppCard(
            border: Border.all(color: AppTheme.success.withOpacity(0.3)),
            child: Row(
              children: [
                Icon(Icons.verified_user_outlined, color: AppTheme.success, size: 24),
                const SizedBox(width: 16),
                const Expanded(
                  child: Text(
                    'All deposits are secured with 256-bit AES encryption and go directly to your non-custodial wallet.',
                    style: TextStyle(fontSize: 13, height: 1.4),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 40),
        ],
      ),
    );
  }
}

class _AltMethodBox extends StatelessWidget {
  final IconData icon;
  final String title;
  final String subtitle;

  const _AltMethodBox({required this.icon, required this.title, required this.subtitle});

  @override
  Widget build(BuildContext context) {
    return AppCard(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      child: Row(
        children: [
          CircleAvatar(
            backgroundColor: AppTheme.primary.withOpacity(0.1),
            child: Icon(icon, color: AppTheme.primary, size: 20),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15)),
                Text(subtitle, style: const TextStyle(color: Colors.grey, fontSize: 12)),
              ],
            ),
          ),
          const Icon(Icons.chevron_right, color: Colors.grey),
        ],
      ),
    );
  }
}
