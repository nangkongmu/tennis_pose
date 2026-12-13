/** 앱 시작점: 저장된 로그인 확인 후 지금 화면(stack 맨 위)을 그린다. */
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { ActivityIndicator, BackHandler, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import CameraScreen from './src/screens/CameraScreen';
import CompareScreen from './src/screens/CompareScreen';
import DemoScreen from './src/screens/DemoScreen';
import HistoryScreen from './src/screens/HistoryScreen';
import HomeScreen from './src/screens/HomeScreen';
import LoginScreen from './src/screens/LoginScreen';
import ResultScreen from './src/screens/ResultScreen';
import UploadScreen from './src/screens/UploadScreen';
import { type Screen, useAppStore } from './src/store/useAppStore';

function CurrentScreen({ screen }: { screen: Screen }) {
  switch (screen.name) {
    case 'login':
      return <LoginScreen />;
    case 'home':
      return <HomeScreen />;
    case 'upload':
      return <UploadScreen />;
    case 'result':
      return <ResultScreen key={screen.analysisId} analysisId={screen.analysisId} />;
    case 'camera':
      return <CameraScreen />;
    case 'history':
      return <HistoryScreen />;
    case 'compare':
      return <CompareScreen beforeId={screen.beforeId} afterId={screen.afterId} />;
    case 'demo':
      return <DemoScreen highlight={screen.highlight} />;
  }
}

export default function App() {
  const { ready, init, stack, back } = useAppStore();

  useEffect(() => {
    init();
  }, [init]);

  // 안드로이드 뒤로 버튼 = 이전 화면
  useEffect(() => {
    const sub = BackHandler.addEventListener('hardwareBackPress', () => back());
    return () => sub.remove();
  }, [back]);

  return (
    <SafeAreaProvider>
      <StatusBar style="dark" />
      {ready ? (
        <CurrentScreen screen={stack[stack.length - 1]} />
      ) : (
        <View style={{ flex: 1, justifyContent: 'center' }}>
          <ActivityIndicator size="large" />
        </View>
      )}
    </SafeAreaProvider>
  );
}
