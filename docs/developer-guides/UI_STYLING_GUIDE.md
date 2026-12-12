# NiData UI Styling Guide

## Design Philosophy

The NiData Streamlit UI is inspired by modern, minimalist design principles, featuring a clean black-and-white color scheme with professional typography and smooth transitions.

---

## Design Elements

### Color Palette

#### Light Mode
- **Primary Background**: `#ffffff` (White)
- **Secondary Background**: `#f8f9fa` (Light Gray)
- **Text Primary**: `#1a1a1a` (Near Black)
- **Text Secondary**: `#6b6b6b` (Medium Gray)
- **Accent Color**: `#000000` (Black)
- **Border Color**: `#e5e5e5` (Light Gray)

#### Dark Mode
- **Primary Background**: `#1a1a1a` (Near Black)
- **Secondary Background**: `#2d2d2d` (Dark Gray)
- **Text Primary**: `#ffffff` (White)
- **Text Secondary**: `#b0b0b0` (Light Gray)
- **Accent Color**: `#ffffff` (White)
- **Border Color**: `#404040` (Medium Gray)

### Typography

**Font Family**: [Inter](https://fonts.google.com/specimen/Inter)
- Modern, professional sans-serif
- Excellent readability
- Clean, minimalist aesthetic

**Font Weights**:
- Light: 300
- Regular: 400
- Medium: 500
- Semibold: 600
- Bold: 700

**Letter Spacing**:
- Headers: `-0.02em` to `-0.03em` (tighter)
- Body: Default

---

## Key Features

### 1. Dark Mode Toggle

A toggle button in the top-right corner allows users to switch between light and dark modes.

**Location**: Top-right corner of the app
**Icon**: 🌙 (Moon) for light mode, ☀️ (Sun) for dark mode
**Persistence**: Mode preference stored in session state

### 2. Clean, Minimal Design

- **Rounded corners** (8-12px border-radius)
- **Subtle shadows** for depth
- **Smooth transitions** (0.2-0.3s)
- **Hover effects** on interactive elements

### 3. Professional Spacing

- **Generous padding** for breathing room
- **Consistent margins** throughout
- **Card-based layout** for content organization

### 4. Accessible Color Contrast

- Light mode: WCAG AA compliant
- Dark mode: WCAG AA compliant
- High contrast for readability

---

## Component Styling

### Buttons

**Default State**:
- Background: `var(--primary-bg)`
- Border: `1px solid var(--border-color)`
- Border radius: `8px`
- Padding: `0.6rem 1.5rem`
- Font weight: `500`

**Hover State**:
- Background: `var(--hover-bg)`
- Border: `1px solid var(--accent-color)`
- Transform: `translateY(-1px)`
- Shadow: Medium shadow

**Primary Button**:
- Background: `var(--accent-color)`
- Color: `var(--primary-bg)`
- No border

### Input Fields

**Style**:
- Border radius: `8px`
- Border: `1px solid var(--border-color)`
- Padding: `0.6rem 1rem`
- Transition: `all 0.2s ease`

**Focus State**:
- Border: `var(--accent-color)`
- Shadow: `0 0 0 2px rgba(0, 0, 0, 0.1)`

### Cards & Containers

**Style**:
- Background: `var(--primary-bg)`
- Border: `1px solid var(--border-color)`
- Border radius: `12px`
- Padding: `1.5rem`
- Shadow: Small shadow (default), medium shadow (hover)

### Step Indicator

**Style**:
- Background: `var(--accent-color)`
- Color: `var(--primary-bg)`
- Border radius: `12px`
- Padding: `1.2rem 2rem`
- Font weight: `600`
- Shadow: Medium shadow

### Alert Boxes

**Success** (Light Mode):
- Background: `#f0fdf4`
- Border: `#86efac`
- Text: `#166534`

**Error** (Light Mode):
- Background: `#fef2f2`
- Border: `#fca5a5`
- Text: `#991b1b`

**Info** (Light Mode):
- Background: `#f0f9ff`
- Border: `#93c5fd`
- Text: `#1e40af`

---

## Customization

### Changing Colors

Edit the CSS variables in `streamlit_app.py`:

```css
:root {
    --primary-bg: #ffffff;
    --secondary-bg: #f8f9fa;
    --text-primary: #1a1a1a;
    --text-secondary: #6b6b6b;
    --accent-color: #000000;
    --border-color: #e5e5e5;
    --hover-bg: #f0f0f0;
}
```

### Changing Fonts

Replace the Google Fonts import:

```css
@import url('https://fonts.googleapis.com/css2?family=YourFont:wght@300;400;500;600;700&display=swap');
```

Update the font-family:

```css
.stApp {
    font-family: 'YourFont', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}
```

### Adding Brand Colors

To add your brand's accent color:

```css
:root {
    --accent-color: #YourBrandColor;
}

[data-theme="dark"] {
    --accent-color: #YourBrandColorLight; /* Lighter version for dark mode */
}
```

---

## Configuration File

The `.streamlit/config.toml` file sets the base Streamlit theme:

```toml
[theme]
base = "light"
primaryColor = "#000000"
backgroundColor = "#ffffff"
secondaryBackgroundColor = "#f8f9fa"
textColor = "#1a1a1a"
font = "sans serif"
```

---

## Best Practices

### 1. Consistency
- Use CSS variables for all colors
- Maintain consistent spacing (0.5rem increments)
- Keep border-radius values uniform per component type

### 2. Accessibility
- Ensure sufficient color contrast (WCAG AA minimum)
- Test with screen readers
- Provide keyboard navigation support
- Use semantic HTML where possible

### 3. Performance
- Use CSS transitions sparingly
- Avoid excessive shadows and effects
- Optimize for mobile devices

### 4. Responsive Design
- Test on different screen sizes
- Use relative units (rem, em) instead of pixels
- Implement mobile-first approach

---

## Browser Compatibility

**Supported Browsers**:
- Chrome/Edge: 90+
- Firefox: 88+
- Safari: 14+

**Known Issues**:
- Custom scrollbar styles (Webkit only)
- CSS variables (IE11 not supported)

---

## Dark Mode Implementation

Dark mode is implemented using CSS custom properties and `data-theme` attribute:

```css
/* Light mode (default) */
:root {
    --primary-bg: #ffffff;
}

/* Dark mode */
[data-theme="dark"] {
    --primary-bg: #1a1a1a;
}
```

JavaScript applies the theme attribute:

```javascript
document.documentElement.setAttribute('data-theme', 'dark');
```

---

## Future Enhancements

Potential design improvements:

1. **Theme Persistence**: Save theme preference to local storage
2. **Custom Themes**: Allow users to create custom color schemes
3. **Accessibility Mode**: High-contrast theme option
4. **Animation Controls**: Allow users to disable animations
5. **Font Size Controls**: Allow users to adjust text size
6. **Responsive Sidebar**: Collapse on mobile devices

---

## Resources

- **Inter Font**: https://fonts.google.com/specimen/Inter
- **CSS Variables**: https://developer.mozilla.org/en-US/docs/Web/CSS/Using_CSS_custom_properties
- **Streamlit Theming**: https://docs.streamlit.io/library/advanced-features/theming
- **WCAG Guidelines**: https://www.w3.org/WAI/WCAG21/quickref/

---

## Support

For questions or issues with the UI styling:
1. Check this guide for customization options
2. Review the CSS in `streamlit_app.py`
3. Test in both light and dark modes
4. Submit an issue on GitHub

---

**Version**: 2.1.0
**Last Updated**: 2026-01-07
**Design Inspired By**: Lovable.app - Modern, minimalist design principles
