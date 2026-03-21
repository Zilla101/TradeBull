import 'dart:ui';
import 'package:flutter/material.dart';
import '../theme/app_theme.dart';

/// Liquid glassmorphism CTA button.
/// Looks premium with blur, gradient border, and hover scale animation.
class LiquidButton extends StatefulWidget {
  final String text;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool isFullWidth;
  final bool isSecondary;
  final Color? color;
  final double height;

  const LiquidButton({
    super.key,
    required this.text,
    this.onPressed,
    this.icon,
    this.isFullWidth = false,
    this.isSecondary = false,
    this.color,
    this.height = 52,
  });

  @override
  State<LiquidButton> createState() => _LiquidButtonState();
}

class _LiquidButtonState extends State<LiquidButton>
    with SingleTickerProviderStateMixin {
  late AnimationController _controller;
  late Animation<double> _scaleAnim;
  bool _isHovered = false;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 150),
    );
    _scaleAnim = Tween<double>(begin: 1.0, end: 0.97).animate(
      CurvedAnimation(parent: _controller, curve: Curves.easeOut),
    );
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _onTapDown(_) => _controller.forward();
  void _onTapUp(_) => _controller.reverse();
  void _onTapCancel() => _controller.reverse();

  @override
  Widget build(BuildContext context) {
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final baseColor = widget.color ?? AppTheme.primary;
    final isDisabled = widget.onPressed == null;

    return MouseRegion(
      onEnter: (_) => setState(() => _isHovered = true),
      onExit: (_) => setState(() => _isHovered = false),
      cursor: isDisabled ? SystemMouseCursors.forbidden : SystemMouseCursors.click,
      child: GestureDetector(
        onTapDown: _onTapDown,
        onTapUp: _onTapUp,
        onTapCancel: _onTapCancel,
        onTap: isDisabled ? null : widget.onPressed,
        child: AnimatedBuilder(
          animation: _scaleAnim,
          builder: (context, child) => Transform.scale(
            scale: _scaleAnim.value,
            child: child,
          ),
          child: SizedBox(
            width: widget.isFullWidth ? double.infinity : null,
            height: widget.height,
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(14),
                gradient: widget.isSecondary
                    ? null
                    : LinearGradient(
                        colors: isDisabled
                            ? [Colors.grey, Colors.grey.shade700]
                            : _isHovered
                                ? [baseColor.withOpacity(0.9), baseColor.withBlue(255)]
                                : [baseColor, baseColor.withBlue(200)],
                        begin: Alignment.topLeft,
                        end: Alignment.bottomRight,
                      ),
                border: Border.all(
                  color: widget.isSecondary
                      ? baseColor.withOpacity(0.6)
                      : baseColor.withOpacity(0.3),
                  width: 1.2,
                ),
                boxShadow: isDisabled || widget.isSecondary
                    ? null
                    : [
                        BoxShadow(
                          color: baseColor.withOpacity(_isHovered ? 0.5 : 0.3),
                          blurRadius: _isHovered ? 20 : 10,
                          spreadRadius: _isHovered ? 1 : 0,
                          offset: const Offset(0, 4),
                        ),
                      ],
              ),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(13),
                child: widget.isSecondary
                    ? BackdropFilter(
                        filter: ImageFilter.blur(sigmaX: 8, sigmaY: 8),
                        child: _buildContent(baseColor, context),
                      )
                    : _buildContent(Colors.white, context),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildContent(Color textColor, BuildContext context) {
    return Container(
      color: widget.isSecondary
          ? AppTheme.primary.withOpacity(0.05)
          : Colors.transparent,
      padding: const EdgeInsets.symmetric(horizontal: 24),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        mainAxisSize: widget.isFullWidth ? MainAxisSize.max : MainAxisSize.min,
        children: [
          if (widget.icon != null) ...[
            Icon(widget.icon, size: 18, color: textColor),
            const SizedBox(width: 8),
          ],
          Text(
            widget.text,
            style: TextStyle(
              color: textColor,
              fontWeight: FontWeight.w700,
              fontSize: 15,
              letterSpacing: 0.2,
            ),
          ),
        ],
      ),
    );
  }
}
