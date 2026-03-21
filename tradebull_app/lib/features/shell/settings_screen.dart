import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/theme/app_theme.dart';
import '../../core/providers/theme_provider.dart';
import '../../core/providers/wallet_list_provider.dart';
import '../../core/services/telegram_service.dart';
import '../../core/widgets/app_card.dart';
import '../../core/widgets/liquid_button.dart';

final _telegramBotTokenProvider = StateProvider<String>((ref) => '');
final _telegramChatIdProvider = StateProvider<String>((ref) => '');
final _maxDrawdownProvider = StateProvider<double>((ref) => 2.0);
final _maxPositionsProvider = StateProvider<int>((ref) => 3);

class SettingsScreen extends ConsumerStatefulWidget {
  const SettingsScreen({super.key});

  @override
  ConsumerState<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends ConsumerState<SettingsScreen> {
  late TextEditingController _claudeController;
  late TextEditingController _telegramTokenController;
  late TextEditingController _telegramChatController;
  bool _testingTelegram = false;

  @override
  void initState() {
    super.initState();
    _claudeController = TextEditingController();
    _telegramTokenController = TextEditingController(
      text: ref.read(_telegramBotTokenProvider),
    );
    _telegramChatController = TextEditingController(
      text: ref.read(_telegramChatIdProvider),
    );
  }

  @override
  void dispose() {
    _claudeController.dispose();
    _telegramTokenController.dispose();
    _telegramChatController.dispose();
    super.dispose();
  }

  Future<void> _testTelegram() async {
    final token = _telegramTokenController.text.trim();
    final chatId = _telegramChatController.text.trim();
    if (token.isEmpty || chatId.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Enter bot token and chat ID first')),
      );
      return;
    }

    setState(() => _testingTelegram = true);
    ref.read(_telegramBotTokenProvider.notifier).state = token;
    ref.read(_telegramChatIdProvider.notifier).state = chatId;

    final svc = TelegramService(botToken: token, chatId: chatId);
    final ok = await svc.testConnection();

    if (!mounted) return;
    setState(() => _testingTelegram = false);
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Text(ok ? '✅ Telegram connected!' : '❌ Failed — check token and chat ID'),
      backgroundColor: ok ? AppTheme.success : AppTheme.error,
      behavior: SnackBarBehavior.floating,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
    ));
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final isDark = theme.brightness == Brightness.dark;
    final themeMode = ref.watch(themeProvider);
    final wallets = ref.watch(walletListProvider);
    final maxDrawdown = ref.watch(_maxDrawdownProvider);
    final maxPositions = ref.watch(_maxPositionsProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Appearance
            _SectionLabel('APPEARANCE'),
            AppCard(
              child: Row(children: [
                const Icon(Icons.dark_mode_outlined, size: 20),
                const SizedBox(width: 12),
                const Expanded(child: Text('Dark Mode', style: TextStyle(fontWeight: FontWeight.w600))),
                Switch(
                  value: themeMode == ThemeMode.dark,
                  activeColor: AppTheme.primary,
                  onChanged: (v) => ref.read(themeProvider.notifier)
                      .setTheme(v ? ThemeMode.dark : ThemeMode.light),
                ),
              ]),
            ),

            const SizedBox(height: 28),
            _SectionLabel('AI CONFIGURATION'),
            AppCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const _SettingLabel(label: 'Claude API Key', sublabel: 'Powers trade analysis and signals'),
                  const SizedBox(height: 10),
                  TextField(
                    controller: _claudeController,
                    obscureText: true,
                    decoration: const InputDecoration(
                      hintText: 'sk-ant-...',
                      prefixIcon: Icon(Icons.key_outlined, size: 20),
                    ),
                  ),
                  const SizedBox(height: 16),
                  const _SettingLabel(label: 'CoinMarketCap API Key', sublabel: 'Pre-configured ✓'),
                  const SizedBox(height: 8),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: AppTheme.success.withOpacity(0.08),
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Row(children: const [
                      Icon(Icons.check_circle, color: AppTheme.success, size: 16),
                      SizedBox(width: 8),
                      Text('c7641a4...b41d (active)', style: TextStyle(fontFamily: 'monospace', fontSize: 12)),
                    ]),
                  ),
                ],
              ),
            ),

            const SizedBox(height: 28),
            _SectionLabel('TELEGRAM ALERTS'),
            AppCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const _SettingLabel(
                    label: 'Bot Token',
                    sublabel: 'Get from @BotFather on Telegram',
                  ),
                  const SizedBox(height: 10),
                  TextField(
                    controller: _telegramTokenController,
                    onChanged: (v) => ref.read(_telegramBotTokenProvider.notifier).state = v,
                    decoration: const InputDecoration(
                      hintText: '1234567890:AAF...',
                      prefixIcon: Icon(Icons.telegram, size: 20),
                    ),
                  ),
                  const SizedBox(height: 12),
                  const _SettingLabel(
                    label: 'Chat ID',
                    sublabel: 'Your Telegram user ID or group chat ID',
                  ),
                  const SizedBox(height: 10),
                  TextField(
                    controller: _telegramChatController,
                    onChanged: (v) => ref.read(_telegramChatIdProvider.notifier).state = v,
                    keyboardType: TextInputType.number,
                    decoration: const InputDecoration(
                      hintText: '-100123456789',
                      prefixIcon: Icon(Icons.chat_outlined, size: 20),
                    ),
                  ),
                  const SizedBox(height: 16),
                  LiquidButton(
                    text: _testingTelegram ? 'Sending...' : 'Test Connection',
                    icon: Icons.send_outlined,
                    isFullWidth: true,
                    isSecondary: true,
                    onPressed: _testingTelegram ? null : _testTelegram,
                  ),
                ],
              ),
            ),

            const SizedBox(height: 28),
            _SectionLabel('RISK MANAGEMENT'),
            AppCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  _SettingLabel(
                    label: 'Max Drawdown per Trade',
                    sublabel: '${maxDrawdown.toStringAsFixed(1)}% of position',
                  ),
                  Slider(
                    value: maxDrawdown,
                    min: 0.5,
                    max: 10.0,
                    divisions: 19,
                    activeColor: AppTheme.primary,
                    label: '${maxDrawdown.toStringAsFixed(1)}%',
                    onChanged: (v) => ref.read(_maxDrawdownProvider.notifier).state = v,
                  ),
                  const SizedBox(height: 8),
                  _SettingLabel(
                    label: 'Max Concurrent Positions',
                    sublabel: '$maxPositions positions at a time',
                  ),
                  Slider(
                    value: maxPositions.toDouble(),
                    min: 1,
                    max: 20,
                    divisions: 19,
                    activeColor: AppTheme.primary,
                    label: '$maxPositions',
                    onChanged: (v) => ref.read(_maxPositionsProvider.notifier).state = v.round(),
                  ),
                ],
              ),
            ),

            const SizedBox(height: 28),
            _SectionLabel('ABOUT'),
            AppCard(
              child: Column(
                children: [
                  _InfoRow(label: 'Version', value: '1.0.0-alpha'),
                  _InfoRow(label: 'Security Model', value: 'Non-custodial'),
                  _InfoRow(label: 'Connected Wallets', value: '${wallets.length}'),
                  _InfoRow(label: 'Verified Wallets', value: '${wallets.where((w) => w.isVerified).length}'),
                ],
              ),
            ),
            const SizedBox(height: 40),
          ],
        ),
      ),
    );
  }
}

class _SectionLabel extends StatelessWidget {
  final String text;
  const _SectionLabel(this.text);

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 12),
    child: Text(text, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.bold, color: Colors.grey, letterSpacing: 1.5)),
  );
}

class _SettingLabel extends StatelessWidget {
  final String label;
  final String sublabel;
  const _SettingLabel({required this.label, required this.sublabel});

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(label, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14)),
      Text(sublabel, style: const TextStyle(color: Colors.grey, fontSize: 12)),
    ],
  );
}

class _InfoRow extends StatelessWidget {
  final String label;
  final String value;
  const _InfoRow({required this.label, required this.value});

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 8),
    child: Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(label, style: const TextStyle(color: Colors.grey)),
        Text(value, style: const TextStyle(fontWeight: FontWeight.w600)),
      ],
    ),
  );
}
