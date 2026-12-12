# NiData Assets Directory

This directory contains static assets for the NiData platform, including logos, images, and other visual resources.

---

## 🎨 Logo Integration

### Required Logo File

**Filename:** `NiData_Logo.png`

**Specifications:**
- **Format:** PNG with transparent background
- **Recommended Size:** 512x512px minimum (square aspect ratio preferred)
- **Design:** Spartan helmet with antlers in circular badge (as per NiData branding)
- **Color Mode:** RGB
- **Bit Depth:** 24-bit or 32-bit (with alpha channel)

### Logo Display Locations

The NiData logo will automatically appear in:

1. **Browser Tab Favicon** - Page icon in browser tabs
2. **Application Header** - Main header on all pages
3. **Left Column** - Small logo in header column layout
4. **Fallback:** If logo file is missing, a target emoji (🎯) is used as placeholder

### Logo Implementation

The logo is automatically detected and displayed by:

**File:** `docker/app/streamlit_app.py`

```python
# Page configuration (lines 40-41)
logo_path = Path(__file__).parent / 'assets' / 'NiData_Logo.png'
page_icon = str(logo_path) if logo_path and logo_path.exists() else "🎯"

# Header rendering (lines 638-656)
if logo_path.exists():
    st.image(str(logo_path), width=80)
else:
    # Emoji fallback
    st.markdown('<div class="main-header">🎯 NiData</div>')
```

---

## 📦 Adding the Logo to Your Deployment

### Option 1: Add Logo Before Building Container

**Best for:** First-time deployment or rebuild

1. Place your `NiData_Logo.png` file in this directory:
   ```bash
   cp /path/to/your/NiData_Logo.png ~/NiData/docker/app/assets/
   ```

2. Verify file is in correct location:
   ```bash
   ls -lh ~/NiData/docker/app/assets/NiData_Logo.png
   ```

3. Rebuild Docker containers (see CONTAINER_REBUILD.md):
   ```bash
   cd ~/NiData/docker/docker
   docker-compose down
   docker-compose build streamlit-app
   docker-compose --profile development up -d
   ```

4. The logo will now appear in the application!

### Option 2: Add Logo to Running Container

**Best for:** Quick updates without rebuild (temporary)

1. Copy logo into running container:
   ```bash
   docker cp /path/to/your/NiData_Logo.png nidata-streamlit:/app/assets/NiData_Logo.png
   ```

2. Restart Streamlit container:
   ```bash
   docker restart nidata-streamlit
   ```

**Note:** This method is temporary - logo will be lost if container is recreated. For permanent deployment, use Option 1.

---

## 🔧 Troubleshooting

### Logo Not Displaying

**Symptoms:**
- Seeing 🎯 emoji instead of logo
- Logo appears broken or missing

**Solutions:**

1. **Verify file exists in container:**
   ```bash
   docker exec nidata-streamlit ls -lh /app/assets/NiData_Logo.png
   ```

2. **Check file permissions:**
   ```bash
   docker exec nidata-streamlit chmod 644 /app/assets/NiData_Logo.png
   ```

3. **Verify Dockerfile copies assets:**

   Check `docker/docker/Dockerfile.streamlit` line 29:
   ```dockerfile
   COPY ../app/assets/ /app/assets/
   ```

4. **Check file format:**
   - Ensure file is PNG format (not JPEG renamed to .png)
   - Verify file is not corrupted
   - Use `file` command to verify:
     ```bash
     file NiData_Logo.png
     # Should output: PNG image data, ...
     ```

5. **Rebuild container:**

   If logo was added after initial build, you must rebuild:
   ```bash
   cd ~/NiData/docker/docker
   docker-compose down
   docker-compose build streamlit-app
   docker-compose up -d
   ```

### Logo Appears Distorted

**Solutions:**

1. **Use square aspect ratio:** Logo should be close to 1:1 (e.g., 512x512px)
2. **Increase resolution:** Minimum 512x512px for crisp display
3. **Use transparent background:** PNG with alpha channel for clean integration

---

## 📁 Assets Directory Structure

```
docker/app/assets/
├── README.md              # This file
├── NiData_Logo.png        # Main logo (ADD THIS FILE)
└── [future assets]        # Additional images, icons, etc.
```

---

## 🚀 Quick Start

**I have the logo file, how do I add it?**

```bash
# 1. Copy logo to assets directory
cp /path/to/NiData_Logo.png ~/NiData/docker/app/assets/

# 2. Rebuild Streamlit container
cd ~/NiData/docker/docker
docker-compose build streamlit-app

# 3. Restart services
docker-compose up -d

# 4. Verify logo appears
# Open http://localhost:8501 and check browser tab + header
```

---

## 📚 Related Documentation

- **Container Rebuild Process:** See `CONTAINER_REBUILD.md`
- **Troubleshooting Guide:** See `TROUBLESHOOTING.md`
- **Main Documentation:** See `../../README.md`

---

**Last Updated:** 2026-01-07
**Maintained By:** NiData Platform Team
