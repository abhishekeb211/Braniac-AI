import React, { useState, useEffect } from 'react';
import { StyleSheet, Text, View, ActivityIndicator, FlatList } from 'react-native';

const API_BASE = 'http://localhost:8000/api/v1'; // Change to server IP

export default function App() {
  const [loading, setLoading] = useState(true);
  const [data, setData] = useState([]);

  useEffect(() => {
    fetch(`${API_BASE}/portfolio/summary`)
      .then(response => response.json())
      .then(json => {
        setData(json.watchlist || []);
        setLoading(false);
      })
      .catch(error => {
        console.error(error);
        setLoading(false);
      });
  }, []);

  return (
    <View style={styles.container}>
      <Text style={styles.title}>StockAI Mobile</Text>
      {loading ? (
        <ActivityIndicator size="large" color="#a855f7" />
      ) : (
        <FlatList
          data={data}
          keyExtractor={item => item.symbol}
          renderItem={({ item }) => (
            <View style={styles.item}>
              <Text style={styles.symbol}>{item.symbol}</Text>
              <Text style={styles.signal}>{item.signal}</Text>
            </View>
          )}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0f172a',
    alignItems: 'center',
    justifyContent: 'center',
    paddingTop: 50,
  },
  title: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#f8fafc',
    marginBottom: 20,
  },
  item: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    width: '100%',
    padding: 15,
    borderBottomWidth: 1,
    borderBottomColor: '#334155',
  },
  symbol: {
    fontSize: 16,
    color: '#f8fafc',
  },
  signal: {
    fontSize: 16,
    color: '#34d399',
    fontWeight: 'bold',
  },
});
