# Data Curator: Cross-Platform Deployment Guide

## 📱 Mobile Application Development

### Android Development

#### React Native Setup
```bash
# Prerequisites
npm install -g @react-native-community/cli
npm install -g react-native

# Create new React Native project
npx react-native init DataCuratorMobile
cd DataCuratorMobile

# Install required dependencies
npm install @react-native-async-storage/async-storage
npm install react-native-image-picker
npm install @react-native-community/netinfo
npm install react-native-document-picker
npm install react-native-fs
npm install axios
npm install @react-query/react-query
npm install react-native-keychain
npm install react-native-push-notification
```

#### Key Mobile Features Implementation

**1. Offline Data Collection**
```javascript
// src/services/OfflineStorage.js
import AsyncStorage from '@react-native-async-storage/async-storage';
import RNFS from 'react-native-fs';

class OfflineStorage {
  async storeDataset(dataset) {
    const key = `dataset_${dataset.id}`;
    await AsyncStorage.setItem(key, JSON.stringify(dataset));
  }

  async storeImage(imageUri, itemId) {
    const fileName = `item_${itemId}.jpg`;
    const destPath = `${RNFS.DocumentDirectoryPath}/${fileName}`;
    await RNFS.copyFile(imageUri, destPath);
    return destPath;
  }

  async syncWithServer() {
    const keys = await AsyncStorage.getAllKeys();
    const datasetKeys = keys.filter(key => key.startsWith('dataset_'));
    
    for (const key of datasetKeys) {
      const dataset = JSON.parse(await AsyncStorage.getItem(key));
      await this.uploadDataset(dataset);
      await AsyncStorage.removeItem(key);
    }
  }
}
```

**2. Camera Integration**
```javascript
// src/components/CameraCapture.js
import {launchCamera, launchImageLibrary} from 'react-native-image-picker';

const CameraCapture = ({onImageCaptured}) => {
  const captureImage = () => {
    const options = {
      mediaType: 'photo',
      quality: 0.8,
      maxWidth: 1024,
      maxHeight: 1024,
    };

    launchCamera(options, (response) => {
      if (response.assets && response.assets[0]) {
        onImageCaptured(response.assets[0]);
      }
    });
  };

  return (
    <TouchableOpacity onPress={captureImage} style={styles.captureButton}>
      <Text>Capture Image</Text>
    </TouchableOpacity>
  );
};
```

**3. API Integration**
```javascript
// src/services/ApiClient.js
import axios from 'axios';
import AsyncStorage from '@react-native-async-storage/async-storage';

class ApiClient {
  constructor() {
    this.baseURL = 'https://api.datacurator.com';
    this.client = axios.create({
      baseURL: this.baseURL,
      timeout: 30000,
    });

    this.setupInterceptors();
  }

  async setupInterceptors() {
    this.client.interceptors.request.use(async (config) => {
      const token = await AsyncStorage.getItem('auth_token');
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    });
  }

  async uploadDataset(formData) {
    return this.client.post('/datasets/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
  }

  async getAnnotationQueue(datasetId) {
    return this.client.get(`/datasets/${datasetId}/items?labeled=false`);
  }
}
```

#### Android Build Configuration
```gradle
// android/app/build.gradle
android {
    compileSdkVersion 33
    
    defaultConfig {
        applicationId "com.datacurator.mobile"
        minSdkVersion 21
        targetSdkVersion 33
        versionCode 1
        versionName "1.0"
        
        // Enable multidex for large apps
        multiDexEnabled true
    }
    
    buildTypes {
        release {
            minifyEnabled true
            proguardFiles getDefaultProguardFile('proguard-android.txt'), 'proguard-rules.pro'
            signingConfig signingConfigs.release
        }
    }
}

dependencies {
    implementation 'androidx.multidex:multidex:2.0.1'
    implementation 'com.facebook.react:react-native:+'
}
```

#### Build and Deploy
```bash
# Debug build
npx react-native run-android

# Release build
cd android
./gradlew assembleRelease

# Generate signed APK
keytool -genkey -v -keystore datacurator-release-key.keystore -alias datacurator -keyalg RSA -keysize 2048 -validity 10000

# Build signed APK
./gradlew assembleRelease
```

### iOS Development

#### React Native iOS Setup
```bash
# iOS prerequisites (macOS only)
sudo gem install cocoapods
cd ios && pod install

# Run on iOS simulator
npx react-native run-ios

# Run on specific device
npx react-native run-ios --device "iPhone 14 Pro"
```

#### iOS-Specific Features
```javascript
// src/services/BiometricAuth.js
import TouchID from 'react-native-touch-id';

class BiometricAuth {
  async authenticate() {
    const biometryType = await TouchID.isSupported();
    
    if (biometryType) {
      try {
        await TouchID.authenticate('Access Data Curator', {
          fallbackLabel: 'Use Passcode',
          unifiedErrors: false,
          passcodeFallback: true,
        });
        return true;
      } catch (error) {
        return false;
      }
    }
    return false;
  }
}
```

#### iOS Build Configuration
```xml
<!-- ios/DataCuratorMobile/Info.plist -->
<dict>
    <key>NSCameraUsageDescription</key>
    <string>Data Curator needs camera access to capture images for datasets</string>
    
    <key>NSPhotoLibraryUsageDescription</key>
    <string>Data Curator needs photo library access to select images</string>
    
    <key>NSFaceIDUsageDescription</key>
    <string>Data Curator uses Face ID for secure authentication</string>
    
    <key>UIBackgroundModes</key>
    <array>
        <string>background-processing</string>
        <string>background-fetch</string>
    </array>
</dict>
```

### Flutter Alternative

#### Flutter Setup
```yaml
# pubspec.yaml
name: datacurator_mobile
description: Data Curator Mobile App

dependencies:
  flutter:
    sdk: flutter
  http: ^0.13.5
  image_picker: ^0.8.6
  sqflite: ^2.2.8
  provider: ^6.0.5
  shared_preferences: ^2.0.15
  local_auth: ^2.1.6
  camera: ^0.10.3
  path_provider: ^2.0.11
```

#### Flutter Implementation
```dart
// lib/services/api_service.dart
import 'dart:convert';
import 'package:http/http.dart' as http;

class ApiService {
  static const String baseUrl = 'https://api.datacurator.com';
  
  Future<List<Dataset>> getDatasets() async {
    final response = await http.get(
      Uri.parse('$baseUrl/datasets'),
      headers: {'Authorization': 'Bearer $token'},
    );
    
    if (response.statusCode == 200) {
      final List<dynamic> data = json.decode(response.body);
      return data.map((json) => Dataset.fromJson(json)).toList();
    }
    throw Exception('Failed to load datasets');
  }
  
  Future<void> uploadImage(String imagePath, String datasetId) async {
    var request = http.MultipartRequest(
      'POST',
      Uri.parse('$baseUrl/datasets/$datasetId/upload'),
    );
    
    request.files.add(await http.MultipartFile.fromPath('file', imagePath));
    request.headers['Authorization'] = 'Bearer $token';
    
    var response = await request.send();
    if (response.statusCode != 200) {
      throw Exception('Upload failed');
    }
  }
}
```

## 🖥️ Desktop Application Development

### Electron (Cross-Platform)

#### Setup
```bash
# Create Electron app
npm init -y
npm install electron --save-dev
npm install electron-builder --save-dev
```

#### Main Process
```javascript
// main.js
const { app, BrowserWindow, Menu, ipcMain } = require('electron');
const path = require('path');
const isDev = require('electron-is-dev');

let mainWindow;

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    webPreferences: {
      nodeIntegration: true,
      contextIsolation: false,
      enableRemoteModule: true,
    },
    icon: path.join(__dirname, 'assets/icon.png'),
  });

  // Load the Streamlit app or local React build
  const startUrl = isDev 
    ? 'http://localhost:8501' 
    : `file://${path.join(__dirname, '../build/index.html')}`;
  
  mainWindow.loadURL(startUrl);

  if (isDev) {
    mainWindow.webContents.openDevTools();
  }

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

app.whenReady().then(createWindow);

// Handle file operations
ipcMain.handle('select-directory', async () => {
  const { dialog } = require('electron');
  const result = await dialog.showOpenDialog(mainWindow, {
    properties: ['openDirectory'],
  });
  return result.filePaths[0];
});

// Auto-updater
const { autoUpdater } = require('electron-updater');
autoUpdater.checkForUpdatesAndNotify();
```

#### Package Configuration
```json
{
  "name": "datacurator-desktop",
  "version": "1.0.0",
  "main": "main.js",
  "scripts": {
    "start": "electron .",
    "build": "electron-builder",
    "dist": "electron-builder --publish=never"
  },
  "build": {
    "appId": "com.datacurator.desktop",
    "productName": "Data Curator",
    "directories": {
      "output": "dist"
    },
    "files": [
      "build/**/*",
      "main.js",
      "package.json"
    ],
    "mac": {
      "category": "public.app-category.productivity",
      "target": "dmg"
    },
    "win": {
      "target": "nsis"
    },
    "linux": {
      "target": "AppImage"
    }
  }
}
```

### Tauri (Rust + Web)

#### Setup
```bash
# Install Tauri CLI
cargo install tauri-cli

# Create Tauri project
cargo tauri init
```

#### Tauri Configuration
```toml
# Cargo.toml
[dependencies]
tauri = { version = "1.0", features = ["api-all"] }
serde = { version = "1.0", features = ["derive"] }
tokio = { version = "1", features = ["full"] }
reqwest = { version = "0.11", features = ["json"] }
```

#### Rust Backend
```rust
// src-tauri/src/main.rs
use tauri::Manager;
use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize)]
struct Dataset {
    id: String,
    name: String,
    item_count: u32,
}

#[tauri::command]
async fn get_datasets() -> Result<Vec<Dataset>, String> {
    let client = reqwest::Client::new();
    let response = client
        .get("http://localhost:8000/datasets")
        .send()
        .await
        .map_err(|e| e.to_string())?;
    
    let datasets: Vec<Dataset> = response
        .json()
        .await
        .map_err(|e| e.to_string())?;
    
    Ok(datasets)
}

#[tauri::command]
async fn upload_files(files: Vec<String>, dataset_id: String) -> Result<String, String> {
    // Implementation for file upload
    Ok("Upload successful".to_string())
}

fn main() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![get_datasets, upload_files])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
```

### .NET MAUI (Windows/macOS/iOS/Android)

#### Project Setup
```xml
<!-- DataCurator.csproj -->
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFrameworks>net7.0-android;net7.0-ios;net7.0-maccatalyst;net7.0-windows10.0.19041.0</TargetFrameworks>
    <OutputType>Exe</OutputType>
    <RootNamespace>DataCurator</RootNamespace>
    <UseMaui>true</UseMaui>
    <SingleProject>true</SingleProject>
    <MauiVersion>7.0.81</MauiVersion>
  </PropertyGroup>

  <ItemGroup>
    <PackageReference Include="Microsoft.Extensions.Logging.Debug" Version="7.0.0" />
    <PackageReference Include="CommunityToolkit.Mvvm" Version="8.2.0" />
    <PackageReference Include="Microsoft.Maui.Controls" Version="7.0.81" />
  </ItemGroup>
</Project>
```

#### MVVM Implementation
```csharp
// ViewModels/DatasetViewModel.cs
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using System.Collections.ObjectModel;

public partial class DatasetViewModel : ObservableObject
{
    [ObservableProperty]
    private ObservableCollection<Dataset> datasets = new();

    [ObservableProperty]
    private bool isLoading;

    private readonly HttpClient httpClient;

    public DatasetViewModel()
    {
        httpClient = new HttpClient();
        httpClient.BaseAddress = new Uri("http://localhost:8000");
    }

    [RelayCommand]
    private async Task LoadDatasetsAsync()
    {
        IsLoading = true;
        try
        {
            var response = await httpClient.GetAsync("/datasets");
            var json = await response.Content.ReadAsStringAsync();
            var datasets = JsonSerializer.Deserialize<List<Dataset>>(json);
            
            Datasets.Clear();
            foreach (var dataset in datasets)
            {
                Datasets.Add(dataset);
            }
        }
        catch (Exception ex)
        {
            // Handle error
        }
        finally
        {
            IsLoading = false;
        }
    }
}
```

## 🌐 Progressive Web App (PWA)

### Service Worker Implementation
```javascript
// public/sw.js
const CACHE_NAME = 'datacurator-v1';
const urlsToCache = [
  '/',
  '/static/js/bundle.js',
  '/static/css/main.css',
  '/manifest.json',
  '/offline.html'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(urlsToCache))
  );
});

self.addEventListener('fetch', (event) => {
  event.respondWith(
    caches.match(event.request)
      .then((response) => {
        // Return cached version or fetch from network
        return response || fetch(event.request);
      }
    )
  );
});

// Background sync for offline uploads
self.addEventListener('sync', (event) => {
  if (event.tag === 'background-sync') {
    event.waitUntil(syncOfflineData());
  }
});

async function syncOfflineData() {
  const offlineData = await getOfflineData();
  for (const data of offlineData) {
    try {
      await uploadToServer(data);
      await removeOfflineData(data.id);
    } catch (error) {
      console.error('Sync failed:', error);
    }
  }
}
```

### Manifest Configuration
```json
{
  "name": "Data Curator",
  "short_name": "DataCurator",
  "description": "AI-powered data management platform",
  "start_url": "/",
  "display": "standalone",
  "theme_color": "#2196F3",
  "background_color": "#ffffff",
  "icons": [
    {
      "src": "/icons/icon-192x192.png",
      "sizes": "192x192",
      "type": "image/png"
    },
    {
      "src": "/icons/icon-512x512.png",
      "sizes": "512x512",
      "type": "image/png"
    }
  ],
  "categories": ["productivity", "utilities"],
  "screenshots": [
    {
      "src": "/screenshots/desktop.png",
      "sizes": "1280x720",
      "type": "image/png",
      "form_factor": "wide"
    }
  ]
}
```

## 🚀 Deployment Strategies

### App Store Distribution

#### Google Play Store
```bash
# Generate signed APK
cd android
./gradlew bundleRelease

# Upload to Play Console
# 1. Create developer account ($25 one-time fee)
# 2. Upload AAB file
# 3. Complete store listing
# 4. Set pricing and distribution
```

#### Apple App Store
```bash
# Archive for distribution
xcodebuild -workspace ios/DataCuratorMobile.xcworkspace \
           -scheme DataCuratorMobile \
           -configuration Release \
           -archivePath build/DataCuratorMobile.xcarchive \
           archive

# Upload to App Store Connect
# Use Xcode or Application Loader
```

#### Microsoft Store
```bash
# Package MSIX
dotnet publish -f net7.0-windows10.0.19041.0 -c Release

# Upload to Partner Center
# Create developer account
# Submit app package
```

### Enterprise Distribution

#### Mobile Device Management (MDM)
```xml
<!-- Enterprise app configuration -->
<dict>
    <key>PayloadType</key>
    <string>com.apple.mdm</string>
    <key>PayloadIdentifier</key>
    <string>com.datacurator.mobile.config</string>
    <key>ServerURL</key>
    <string>https://api.datacurator.com</string>
    <key>AllowUntrustedTLS</key>
    <false/>
</dict>
```

#### Desktop Deployment
```bash
# Windows - Group Policy deployment
msiexec /i DataCurator.msi /quiet ALLUSERS=1

# macOS - Package deployment
sudo installer -pkg DataCurator.pkg -target /

# Linux - Package managers
sudo apt install ./datacurator.deb
sudo rpm -i datacurator.rpm
```

### Cloud Deployment

#### Kubernetes Deployment
```yaml
# k8s/mobile-backend.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: datacurator-mobile-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: datacurator-mobile-api
  template:
    metadata:
      labels:
        app: datacurator-mobile-api
    spec:
      containers:
      - name: api
        image: datacurator/mobile-api:latest
        ports:
        - containerPort: 8000
        env:
        - name: DATABASE_TYPE
          value: "postgresql"
        - name: VECTOR_DB_TYPE
          value: "pgvector"
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "500m"
```

## 📊 Performance Optimization

### Mobile Optimization
```javascript
// Lazy loading for large datasets
const LazyDatasetList = React.lazy(() => import('./DatasetList'));

// Image compression before upload
import ImageResizer from 'react-native-image-resizer';

const compressImage = async (imageUri) => {
  const resized = await ImageResizer.createResizedImage(
    imageUri,
    800,
    600,
    'JPEG',
    80
  );
  return resized.uri;
};

// Offline-first data management
class OfflineFirstStore {
  async syncData() {
    const isOnline = await NetInfo.fetch().then(state => state.isConnected);
    
    if (isOnline) {
      await this.uploadPendingData();
      await this.downloadLatestData();
    }
  }
}
```

### Desktop Optimization
```javascript
// Electron main process optimization
app.commandLine.appendSwitch('--enable-features', 'VaapiVideoDecoder');
app.commandLine.appendSwitch('--disable-features', 'VizDisplayCompositor');

// Memory management
const { systemPreferences } = require('electron');
const totalMemory = systemPreferences.getSystemMemoryInfo().total;

if (totalMemory < 8 * 1024 * 1024) { // Less than 8GB
  app.commandLine.appendSwitch('--max-old-space-size', '4096');
}
```

## 🔒 Security Considerations

### Mobile Security
```javascript
// Secure storage
import { Keychain } from 'react-native-keychain';

const storeCredentials = async (username, password) => {
  await Keychain.setCredentials('datacurator', username, password);
};

// Certificate pinning
const certificatePinning = {
  hostname: 'api.datacurator.com',
  sslPinning: {
    certs: ['sha256/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=']
  }
};
```

### Desktop Security
```javascript
// Electron security best practices
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('electronAPI', {
  uploadFile: (filePath) => ipcRenderer.invoke('upload-file', filePath),
  // Never expose entire ipcRenderer
});

// Content Security Policy
app.on('web-contents-created', (event, contents) => {
  contents.on('will-navigate', (event, navigationUrl) => {
    const parsedUrl = new URL(navigationUrl);
    
    if (parsedUrl.origin !== 'https://api.datacurator.com') {
      event.preventDefault();
    }
  });
});
```

---

This deployment guide provides comprehensive instructions for building Data Curator applications across all major platforms, ensuring consistent functionality and user experience while maintaining security and performance standards.