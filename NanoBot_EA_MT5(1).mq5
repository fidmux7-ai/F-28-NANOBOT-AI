//+------------------------------------------------------------------+
//|                                                                  |
//|   ███╗   ██╗ █████╗ ███╗   ██╗ ██████╗ ██████╗  ██████╗ ████████╗|
//|   ████╗  ██║██╔══██╗████╗  ██║██╔═══██╗██╔══██╗██╔═══██╗╚══██╔══╝|
//|   ██╔██╗ ██║███████║██╔██╗ ██║██║   ██║██████╔╝██║   ██║   ██║   |
//|   ██║╚██╗██║██╔══██║██║╚██╗██║██║   ██║██╔══██╗██║   ██║   ██║   |
//|   ██║ ╚████║██║  ██║██║ ╚████║╚██████╔╝██████╔╝╚██████╔╝   ██║   |
//|   ╚═╝  ╚═══╝╚═╝  ╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═════╝  ╚═════╝   ╚═╝   |
//|                                                                  |
//+------------------------------------------------------------------+
//|  NanoBot_EA_MT5.mq5                                              |
//|  Version  : 1.0.0                                                |
//|  Tarehe   : 2026                                                 |
//|  Platform : MetaTrader 5                                         |
//|                                                                  |
//|  KAZI YA EA HILI:                                                |
//|  EA hili ni "mikono" ya NanoBot AI — Python ndiye "ubongo"       |
//|  EA linafanya:                                                   |
//|    1. Kutuma OHLCV + Tick data kwa Python AI (kila tick/bar)     |
//|    2. Kupokea commands kutoka Python (BUY/SELL/CLOSE/MODIFY)     |
//|    3. Kutekeleza orders moja kwa moja kwenye broker              |
//|    4. Kusimamia trailing stop na SL/TP modifications             |
//|    5. Kutuma taarifa za account na positions kwa Python          |
//|                                                                  |
//|  MAWASILIANO — ZeroMQ Sockets:                                   |
//|  ┌────────────────────────────────────────────────────────────┐  |
//|  │  PUSH (EA→Python)   : Port DataPort  → OHLCV, ticks       │  |
//|  │  PULL (Python→EA)   : Port CmdPort   → Commands           │  |
//|  │  SUB  (Python→EA)   : Port SignalPort→ Broadcast signals  │  |
//|  │  REQ  (EA↔Python)   : Port RpcPort   → Status queries     │  |
//|  └────────────────────────────────────────────────────────────┘  |
//|                                                                  |
//|  ACCOUNTS ZINAZOTUMIKA (1 EA kwa zote):                          |
//|  ┌────────────────────────────────────────────────────────────┐  |
//|  │  EXNESS MT5 → DataPort=32768 CmdPort=32769                │  |
//|  │  DERIV  MT5 → DataPort=32778 CmdPort=32779 (+10)          │  |
//|  └────────────────────────────────────────────────────────────┘  |
//|  EA inajua ni account gani kwa kuangalia AccountCompany()        |
//|  au LoginID inayolingana na settings                             |
//|                                                                  |
//|  MAHITAJI:                                                       |
//|    1. ZeroMQ DLL: Mqlzmq.dll kwenye MQL5\Libraries\             |
//|       Pakua: https://github.com/dingmaotu/mql-zmq               |
//|    2. Allow DLL imports: Tools → Options → Expert Advisors       |
//|    3. Allow Automated Trading                                    |
//|    4. Python BRIDGE_SERVER.py inapaswa kuwa ikiendesha           |
//|                                                                  |
//+------------------------------------------------------------------+

#property copyright   "NanoBot AI"
#property version     "1.00"
#property description "NanoBot AI Bridge EA — Python AI ↔ MT5"
#property strict

//+------------------------------------------------------------------+
//|  IMPORTS — ZeroMQ Library                                        |
//+------------------------------------------------------------------+
#include <Zmq/Zmq.mqh>

//+------------------------------------------------------------------+
//|  INPUT PARAMETERS                                                |
//+------------------------------------------------------------------+

//--- Account Detection
input string   AccountID          = "AUTO";      // Account ID (AUTO=detect, EXNESS/DERIV)
input int      ExnessLoginID      = 0;           // Exness Login (0=auto-detect)
input int      DerivLoginID       = 0;           // Deriv Login (0=auto-detect)

//--- ZeroMQ Ports
input int      DataPort           = 32768;       // PUSH: EA→Python (OHLCV/ticks)
input int      CmdPort            = 32769;       // PULL: Python→EA (commands)
input int      SignalPort         = 32770;       // SUB: Python broadcast
input int      RpcPort            = 32771;       // REP: Status queries

//--- Data Sending
input bool     SendTicks          = true;        // Tuma tick data kila tick
input bool     SendOHLCV          = true;        // Tuma bar mpya kila timeframe
input string   Timeframes         = "M5,M15,H1,H4,D1"; // Timeframes za kutuma
input int      MaxBarsPerSend     = 100;         // Bars nyingi zaidi kwa batch

//--- Order Execution
input bool     AllowBuy           = true;        // Ruhusu BUY orders
input bool     AllowSell          = true;        // Ruhusu SELL orders
input bool     AllowClose         = true;        // Ruhusu kufunga positions
input double   MaxLot             = 5.0;         // Lot kubwa zaidi inayoruhusiwa
input double   MinLot             = 0.001;       // Lot ndogo zaidi
input int      MaxSlippage        = 30;          // Max slippage kwa points
input int      MaxRetries         = 3;           // Jaribu order mara ngapi

//--- Safety
input double   MaxDailyLossPct    = 5.0;         // % hasara ya siku → simama
input bool     EmergencyStopMode  = false;       // True = zuia orders zote
input bool     UseOnlyMagicOrders = true;        // Simamia NanoBot orders tu

//--- Heartbeat
input int      HeartbeatSec       = 10;          // Tuma heartbeat kila N sekunde
input int      AccountInfoSec     = 30;          // Tuma account info kila N sekunde

//--- Debug
input bool     DebugMode          = false;       // True = log kila kitu

//+------------------------------------------------------------------+
//|  CONSTANTS                                                       |
//+------------------------------------------------------------------+
#define EA_VERSION       "1.0.0"
#define EA_NAME          "NanoBot_EA_MT5"
#define ZMQ_HOST         "tcp://localhost:"
#define MSG_SEP          "|"

// Message types → Python
#define MSG_TICK         "TICK"
#define MSG_OHLCV        "OHLCV"
#define MSG_HEARTBEAT    "HEARTBEAT"
#define MSG_TRADE_EVENT  "TRADE_EVENT"
#define MSG_ACCOUNT_INFO "ACCOUNT_INFO"
#define MSG_POSITION     "POSITION"
#define MSG_ERROR        "ERROR"
#define MSG_STATUS       "STATUS"

// Command types ← Python
#define CMD_BUY          "BUY"
#define CMD_SELL         "SELL"
#define CMD_CLOSE        "CLOSE"
#define CMD_MODIFY       "MODIFY"
#define CMD_CLOSE_ALL    "CLOSE_ALL"
#define CMD_SET_SL       "SET_SL"
#define CMD_SET_TP       "SET_TP"
#define CMD_PING         "PING"
#define CMD_GET_POSITIONS "GET_POSITIONS"
#define CMD_GET_ACCOUNT  "GET_ACCOUNT"

// Order filling
#define FILL_IOC         ORDER_FILLING_IOC
#define FILL_FOK         ORDER_FILLING_FOK
#define FILL_RETURN      ORDER_FILLING_RETURN

//+------------------------------------------------------------------+
//|  GLOBAL VARIABLES                                                |
//+------------------------------------------------------------------+

// ZeroMQ objects
Context   g_ctx;
Socket    g_push(g_ctx, ZMQ_PUSH);    // EA → Python (data)
Socket    g_pull(g_ctx, ZMQ_PULL);    // Python → EA (commands)
Socket    g_sub (g_ctx, ZMQ_SUB);     // Python → EA (broadcast)
Socket    g_rep (g_ctx, ZMQ_REP);     // RPC (queries)

// State
bool      g_connected       = false;
string    g_account_id      = "UNKNOWN";
string    g_broker_name     = "";
bool      g_is_exness       = false;
bool      g_is_deriv        = false;
datetime  g_last_heartbeat  = 0;
datetime  g_last_acct_info  = 0;
datetime  g_last_bar_times[];    // Wakati wa bar ya mwisho kwa kila TF
string    g_timeframes[];        // Timeframes zilizochaguliwa
int       g_tf_count        = 0;
double    g_day_start_balance= 0.0;
double    g_max_daily_loss   = 0.0;
bool      g_daily_limit_hit  = false;
int       g_total_sent      = 0;
int       g_total_received  = 0;
int       g_total_executed  = 0;
int       g_errors          = 0;

//+------------------------------------------------------------------+
//|  HELPER — JSON Building                                          |
//+------------------------------------------------------------------+

// Tengeneza JSON string rahisi bila library
string JsonStr(string key, string val) {
    return "\"" + key + "\":\"" + val + "\"";
}
string JsonNum(string key, double val, int digits=5) {
    return "\"" + key + "\":" + DoubleToString(val, digits);
}
string JsonInt(string key, long val) {
    return "\"" + key + "\":" + IntegerToString(val);
}
string JsonBool(string key, bool val) {
    return "\"" + key + "\":" + (val ? "true" : "false");
}
string JsonWrap(string content) {
    return "{" + content + "}";
}

//+------------------------------------------------------------------+
//|  ACCOUNT DETECTION                                               |
//+------------------------------------------------------------------+

string DetectAccountID() {
    string company = AccountInfoString(ACCOUNT_COMPANY);
    long   login   = AccountInfoInteger(ACCOUNT_LOGIN);
    g_broker_name  = company;

    // Angalia kwa jina la broker
    if (StringFind(StringToLower(company), "exness") >= 0) {
        g_is_exness = true;
        return "EXNESS_MT5";
    }
    if (StringFind(StringToLower(company), "deriv")  >= 0 ||
        StringFind(StringToLower(company), "binary") >= 0) {
        g_is_deriv  = true;
        return "DERIV_MT5";
    }

    // Angalia kwa login ID
    if (ExnessLoginID > 0 && login == ExnessLoginID) {
        g_is_exness = true;
        return "EXNESS_MT5";
    }
    if (DerivLoginID > 0 && login == DerivLoginID) {
        g_is_deriv = true;
        return "DERIV_MT5";
    }

    // Manual override
    if (AccountID != "AUTO" && AccountID != "") {
        if (StringFind(AccountID, "EXNESS") >= 0) g_is_exness = true;
        if (StringFind(AccountID, "DERIV")  >= 0) g_is_deriv  = true;
        return AccountID;
    }

    // Fallback
    return "MT5_ACCOUNT_" + IntegerToString(login);
}

int GetDataPort() {
    if (DataPort != 32768) return DataPort;   // Manual override
    return g_is_deriv ? 32778 : 32768;
}
int GetCmdPort() {
    if (CmdPort != 32769) return CmdPort;
    return g_is_deriv ? 32779 : 32769;
}
int GetSignalPort() {
    if (SignalPort != 32770) return SignalPort;
    return g_is_deriv ? 32780 : 32770;
}
int GetRpcPort() {
    if (RpcPort != 32771) return RpcPort;
    return g_is_deriv ? 32781 : 32771;
}

//+------------------------------------------------------------------+
//|  TIMEFRAME PARSING                                               |
//+------------------------------------------------------------------+

ENUM_TIMEFRAMES TFFromString(string tf) {
    if (tf == "M1")  return PERIOD_M1;
    if (tf == "M5")  return PERIOD_M5;
    if (tf == "M15") return PERIOD_M15;
    if (tf == "M30") return PERIOD_M30;
    if (tf == "H1")  return PERIOD_H1;
    if (tf == "H4")  return PERIOD_H4;
    if (tf == "D1")  return PERIOD_D1;
    if (tf == "W1")  return PERIOD_W1;
    if (tf == "MN1") return PERIOD_MN1;
    return PERIOD_H1;
}

string TFToString(ENUM_TIMEFRAMES tf) {
    switch(tf) {
        case PERIOD_M1:  return "M1";
        case PERIOD_M5:  return "M5";
        case PERIOD_M15: return "M15";
        case PERIOD_M30: return "M30";
        case PERIOD_H1:  return "H1";
        case PERIOD_H4:  return "H4";
        case PERIOD_D1:  return "D1";
        case PERIOD_W1:  return "W1";
        case PERIOD_MN1: return "MN1";
        default:         return "H1";
    }
}

void ParseTimeframes() {
    string tfs[];
    int n = StringSplit(Timeframes, ',', tfs);
    g_tf_count = 0;
    ArrayResize(g_timeframes, n);
    ArrayResize(g_last_bar_times, n);
    for (int i = 0; i < n; i++) {
        string tf = tfs[i];
        StringTrimLeft(tf);
        StringTrimRight(tf);
        if (tf != "") {
            g_timeframes[g_tf_count]    = tf;
            g_last_bar_times[g_tf_count]= 0;
            g_tf_count++;
        }
    }
}

//+------------------------------------------------------------------+
//|  ZeroMQ — KUANZISHA SOCKETS                                      |
//+------------------------------------------------------------------+

bool InitSockets() {
    int data_port   = GetDataPort();
    int cmd_port    = GetCmdPort();
    int signal_port = GetSignalPort();
    int rpc_port    = GetRpcPort();

    Print("NanoBot EA: Inaanzisha sockets...");
    Print("  Account   : ", g_account_id);
    Print("  Broker    : ", g_broker_name);
    Print("  PUSH (data)  : ", ZMQ_HOST, data_port);
    Print("  PULL (cmd)   : ", ZMQ_HOST, cmd_port);
    Print("  SUB (signal) : ", ZMQ_HOST, signal_port);
    Print("  REP (rpc)    : ", ZMQ_HOST, rpc_port);

    // PUSH — EA → Python (kutuma data)
    g_push.setLinger(0);
    g_push.setSendHighWaterMark(5000);
    if (!g_push.connect(ZMQ_HOST + IntegerToString(data_port))) {
        Print("❌ PUSH socket imeshindwa: ", data_port);
        return false;
    }
    Print("✅ PUSH connected: ", data_port);

    // PULL — Python → EA (kupokea commands)
    g_pull.setLinger(0);
    g_pull.setReceiveHighWaterMark(5000);
    g_pull.setReceiveTimeout(0);   // Non-blocking
    if (!g_pull.connect(ZMQ_HOST + IntegerToString(cmd_port))) {
        Print("❌ PULL socket imeshindwa: ", cmd_port);
        return false;
    }
    Print("✅ PULL connected: ", cmd_port);

    // SUB — Python broadcast (subscribe signals)
    g_sub.setLinger(0);
    g_sub.setReceiveTimeout(0);
    g_sub.connect(ZMQ_HOST + IntegerToString(signal_port));
    g_sub.subscribe("");   // Subscribe kwa messages zote
    Print("✅ SUB connected: ", signal_port);

    // REP — RPC queries kutoka Python
    g_rep.setLinger(0);
    g_rep.setReceiveTimeout(0);
    g_rep.connect(ZMQ_HOST + IntegerToString(rpc_port));
    Print("✅ REP connected: ", rpc_port);

    g_connected = true;
    Print("✅ NanoBot EA: Sockets zote zimeanzishwa!");
    return true;
}

void CloseSockets() {
    g_push.disconnect(ZMQ_HOST + IntegerToString(GetDataPort()));
    g_pull.disconnect(ZMQ_HOST + IntegerToString(GetCmdPort()));
    g_sub.disconnect (ZMQ_HOST + IntegerToString(GetSignalPort()));
    g_rep.disconnect (ZMQ_HOST + IntegerToString(GetRpcPort()));
    g_ctx.shutdown();
    g_ctx.destroy();
    g_connected = false;
    Print("NanoBot EA: Sockets zimefungwa");
}

//+------------------------------------------------------------------+
//|  SEND DATA — EA → Python                                         |
//+------------------------------------------------------------------+

bool SendMessage(string msg) {
    if (!g_connected) return false;
    ZmqMsg zmsg(msg);
    if (g_push.send(zmsg, true)) {
        g_total_sent++;
        if (DebugMode) Print("SENT: ", StringSubstr(msg, 0, 120));
        return true;
    }
    return false;
}

// Tuma Tick ya sasa
void SendTick(string symbol) {
    MqlTick tick;
    if (!SymbolInfoTick(symbol, tick)) return;

    string msg = JsonWrap(
        JsonStr ("type",       MSG_TICK)       + "," +
        JsonStr ("symbol",     symbol)         + "," +
        JsonStr ("account_id", g_account_id)   + "," +
        JsonNum ("bid",        tick.bid,    8)  + "," +
        JsonNum ("ask",        tick.ask,    8)  + "," +
        JsonNum ("last",       tick.last,   8)  + "," +
        JsonInt ("volume",     tick.volume)     + "," +
        JsonInt ("time",       tick.time)       + "," +
        JsonNum ("spread",     (tick.ask - tick.bid) / SymbolInfoDouble(symbol, SYMBOL_POINT) / 10.0, 2)
    );
    SendMessage(msg);
}

// Tuma OHLCV bar ya mwisho
void SendOHLCVBar(string symbol, string tf_str) {
    ENUM_TIMEFRAMES tf = TFFromString(tf_str);
    MqlRates rates[];
    if (CopyRates(symbol, tf, 1, 1, rates) < 1) return;

    MqlRates r = rates[0];
    string msg = JsonWrap(
        JsonStr ("type",       MSG_OHLCV)      + "," +
        JsonStr ("symbol",     symbol)          + "," +
        JsonStr ("timeframe",  tf_str)          + "," +
        JsonStr ("account_id", g_account_id)   + "," +
        JsonNum ("open",       r.open,  8)      + "," +
        JsonNum ("high",       r.high,  8)      + "," +
        JsonNum ("low",        r.low,   8)      + "," +
        JsonNum ("close",      r.close, 8)      + "," +
        JsonInt ("volume",     r.tick_volume)   + "," +
        JsonInt ("spread",     r.spread)        + "," +
        JsonInt ("time",       r.time)
    );
    SendMessage(msg);
}

// Tuma Heartbeat
void SendHeartbeat() {
    string msg = JsonWrap(
        JsonStr ("type",       MSG_HEARTBEAT)  + "," +
        JsonStr ("account_id", g_account_id)   + "," +
        JsonStr ("broker",     g_broker_name)  + "," +
        JsonStr ("ea_version", EA_VERSION)     + "," +
        JsonInt ("time",       TimeCurrent())  + "," +
        JsonInt ("sent",       g_total_sent)   + "," +
        JsonInt ("received",   g_total_received)+"," +
        JsonInt ("executed",   g_total_executed)+"," +
        JsonBool("daily_limit",g_daily_limit_hit)
    );
    SendMessage(msg);
    g_last_heartbeat = TimeCurrent();
}

// Tuma Account Info
void SendAccountInfo() {
    long   login      = AccountInfoInteger(ACCOUNT_LOGIN);
    double balance    = AccountInfoDouble (ACCOUNT_BALANCE);
    double equity     = AccountInfoDouble (ACCOUNT_EQUITY);
    double margin     = AccountInfoDouble (ACCOUNT_MARGIN);
    double free_margin= AccountInfoDouble (ACCOUNT_MARGIN_FREE);
    double margin_lvl = AccountInfoDouble (ACCOUNT_MARGIN_LEVEL);
    long   leverage   = AccountInfoInteger(ACCOUNT_LEVERAGE);
    string currency   = AccountInfoString (ACCOUNT_CURRENCY);
    string server     = AccountInfoString (ACCOUNT_SERVER);
    bool   is_demo    = (AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_DEMO);

    string msg = JsonWrap(
        JsonStr ("type",        MSG_ACCOUNT_INFO) + "," +
        JsonStr ("account_id",  g_account_id)     + "," +
        JsonInt ("login",       login)            + "," +
        JsonNum ("balance",     balance,    2)    + "," +
        JsonNum ("equity",      equity,     2)    + "," +
        JsonNum ("margin",      margin,     2)    + "," +
        JsonNum ("free_margin", free_margin, 2)   + "," +
        JsonNum ("margin_level",margin_lvl, 2)    + "," +
        JsonInt ("leverage",    leverage)         + "," +
        JsonStr ("currency",    currency)         + "," +
        JsonStr ("server",      server)           + "," +
        JsonBool("is_demo",     is_demo)
    );
    SendMessage(msg);
    g_last_acct_info = TimeCurrent();
}

// Tuma Position Update
void SendPositionUpdate(ulong ticket) {
    if (!PositionSelectByTicket(ticket)) return;

    string sym    = PositionGetString(POSITION_SYMBOL);
    int    type   = (int)PositionGetInteger(POSITION_TYPE);
    double vol    = PositionGetDouble(POSITION_VOLUME);
    double open_p = PositionGetDouble(POSITION_PRICE_OPEN);
    double sl     = PositionGetDouble(POSITION_SL);
    double tp     = PositionGetDouble(POSITION_TP);
    double cur_p  = PositionGetDouble(POSITION_PRICE_CURRENT);
    double profit = PositionGetDouble(POSITION_PROFIT);
    long   magic  = PositionGetInteger(POSITION_MAGIC);
    long   open_t = PositionGetInteger(POSITION_TIME);
    string comment= PositionGetString(POSITION_COMMENT);

    string msg = JsonWrap(
        JsonStr ("type",        MSG_POSITION)    + "," +
        JsonStr ("account_id",  g_account_id)    + "," +
        JsonInt ("ticket",      (long)ticket)    + "," +
        JsonStr ("symbol",      sym)             + "," +
        JsonStr ("direction",   type == 0 ? "BUY" : "SELL") + "," +
        JsonNum ("lot",         vol,    3)        + "," +
        JsonNum ("entry_price", open_p, 8)        + "," +
        JsonNum ("current_price",cur_p, 8)        + "," +
        JsonNum ("sl",          sl,     8)        + "," +
        JsonNum ("tp",          tp,     8)        + "," +
        JsonNum ("profit",      profit, 2)        + "," +
        JsonInt ("magic",       magic)            + "," +
        JsonStr ("comment",     comment)          + "," +
        JsonInt ("open_time",   open_t)
    );
    SendMessage(msg);
}

// Tuma matokeo ya Trade execution
void SendTradeEvent(ulong ticket, string action, bool success,
                    double fill_price=0, int error_code=0, string error_msg="") {
    string msg = JsonWrap(
        JsonStr ("type",        MSG_TRADE_EVENT) + "," +
        JsonStr ("account_id",  g_account_id)    + "," +
        JsonInt ("ticket",      (long)ticket)    + "," +
        JsonStr ("action",      action)          + "," +
        JsonBool("success",     success)         + "," +
        JsonNum ("fill_price",  fill_price, 8)   + "," +
        JsonInt ("error_code",  error_code)      + "," +
        JsonStr ("error_msg",   error_msg)       + "," +
        JsonInt ("time",        TimeCurrent())
    );
    SendMessage(msg);
}

// Tuma Error
void SendError(int code, string message, string context="") {
    string msg = JsonWrap(
        JsonStr ("type",       MSG_ERROR)       + "," +
        JsonStr ("account_id", g_account_id)    + "," +
        JsonInt ("code",       code)            + "," +
        JsonStr ("message",    message)         + "," +
        JsonStr ("context",    context)         + "," +
        JsonInt ("time",       TimeCurrent())
    );
    SendMessage(msg);
    g_errors++;
}

// Tuma positions zote kwa ujumla
void SendAllPositions() {
    int total = PositionsTotal();
    for (int i = 0; i < total; i++) {
        ulong ticket = PositionGetTicket(i);
        if (ticket > 0 && (!UseOnlyMagicOrders ||
            IsNanoBotPosition(ticket))) {
            SendPositionUpdate(ticket);
        }
    }
}

//+------------------------------------------------------------------+
//|  JSON PARSING — Simple parser kwa commands                       |
//+------------------------------------------------------------------+

// Tafuta thamani ya field kwenye JSON string rahisi
string JsonGetStr(string json, string key) {
    string search = "\"" + key + "\":\"";
    int pos = StringFind(json, search);
    if (pos < 0) return "";
    pos += StringLen(search);
    int end = StringFind(json, "\"", pos);
    if (end < 0) return "";
    return StringSubstr(json, pos, end - pos);
}

double JsonGetDbl(string json, string key) {
    string search = "\"" + key + "\":";
    int pos = StringFind(json, search);
    if (pos < 0) return 0.0;
    pos += StringLen(search);
    // Skip quote kama ipo
    if (StringGetCharacter(json, pos) == '"') pos++;
    int end = pos;
    while (end < StringLen(json)) {
        ushort c = StringGetCharacter(json, end);
        if (c == ',' || c == '}' || c == '"' || c == ' ') break;
        end++;
    }
    return StringToDouble(StringSubstr(json, pos, end - pos));
}

long JsonGetLng(string json, string key) {
    return (long)JsonGetDbl(json, key);
}

bool JsonGetBool(string json, string key) {
    string search = "\"" + key + "\":";
    int pos = StringFind(json, search);
    if (pos < 0) return false;
    pos += StringLen(search);
    string val = StringSubstr(json, pos, 5);
    return StringFind(val, "true") >= 0;
}

//+------------------------------------------------------------------+
//|  ORDER EXECUTION ENGINE                                          |
//+------------------------------------------------------------------+

// Angalia kama position ni ya NanoBot (kwa magic number range)
bool IsNanoBotPosition(ulong ticket) {
    if (!PositionSelectByTicket(ticket)) return false;
    long magic = PositionGetInteger(POSITION_MAGIC);
    // NanoBot magic ranges: 130001-130007 (Exness), 141001-142007 (Deriv)
    return (magic >= 130001 && magic <= 142999);
}

// Angalia kama biashara inaruhusiwa
bool IsTradingAllowed(string symbol, string direction) {
    // Emergency stop
    if (EmergencyStopMode) {
        Print("❌ Emergency Stop Mode — biashara imezuiwa");
        return false;
    }

    // Daily loss limit
    if (g_daily_limit_hit) {
        Print("❌ Daily loss limit imefikiwa — biashara imezuiwa");
        return false;
    }

    // Direction check
    if (direction == "BUY"  && !AllowBuy)  return false;
    if (direction == "SELL" && !AllowSell) return false;
    if (direction == "CLOSE"&& !AllowClose)return false;

    // Terminal trading allowed
    if (!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED)) {
        Print("❌ Trading imezuiwa kwenye terminal");
        return false;
    }
    if (!MQLInfoInteger(MQL_TRADE_ALLOWED)) {
        Print("❌ EA haina ruhusa ya biashara (allow_trading)");
        return false;
    }

    // Symbol trading hours
    if (!SymbolInfoInteger(symbol, SYMBOL_TRADE_MODE)) {
        Print("❌ Symbol ", symbol, " haifanyi biashara saa hizi");
        return false;
    }

    return true;
}

// Pata filling mode inayofaa kwa broker
ENUM_ORDER_TYPE_FILLING GetFillingMode(string symbol) {
    long fill_modes = SymbolInfoInteger(symbol, SYMBOL_FILLING_FLAGS);

    // Jaribu IOC kwanza (inafaa kwa Exness)
    if ((fill_modes & SYMBOL_FILLING_IOC) != 0)
        return ORDER_FILLING_IOC;

    // FOK (Fill or Kill)
    if ((fill_modes & SYMBOL_FILLING_FOK) != 0)
        return ORDER_FILLING_FOK;

    // Return (inafaa kwa Deriv)
    return ORDER_FILLING_RETURN;
}

// Validate lot size
double ValidateLot(string symbol, double lot) {
    double min_lot  = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN);
    double max_lot  = SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX);
    double lot_step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);

    // Clamp
    lot = MathMax(min_lot, MathMin(max_lot, lot));
    lot = MathMax(MinLot,  MathMin(MaxLot, lot));

    // Round kwa lot step
    if (lot_step > 0) {
        lot = MathFloor(lot / lot_step) * lot_step;
        lot = MathMax(min_lot, lot);
    }

    // Round decimals
    int digits = 0;
    if (lot_step < 0.1) digits = 3;
    else if (lot_step < 1.0) digits = 2;
    else digits = 1;

    return NormalizeDouble(lot, digits);
}

// Normalize price kwa symbol
double NormalizePrice(string symbol, double price) {
    int digits = (int)SymbolInfoInteger(symbol, SYMBOL_DIGITS);
    return NormalizeDouble(price, digits);
}

// Tekeleza BUY order
ulong ExecuteBuy(string symbol, double lot, double sl, double tp1,
                 double tp2, long magic, string comment, double entry_price=0) {
    if (!IsTradingAllowed(symbol, "BUY")) return 0;

    lot = ValidateLot(symbol, lot);
    if (lot <= 0) {
        SendError(1001, "Lot si sahihi: " + DoubleToString(lot,3), symbol);
        return 0;
    }

    MqlTradeRequest  req = {};
    MqlTradeResult   res = {};

    req.action       = TRADE_ACTION_DEAL;
    req.symbol       = symbol;
    req.volume       = lot;
    req.type         = ORDER_TYPE_BUY;
    req.type_filling = GetFillingMode(symbol);
    req.deviation    = MaxSlippage;
    req.magic        = magic;
    req.comment      = StringSubstr(comment, 0, 31);

    // Market order au limit order
    if (entry_price > 0) {
        req.price = NormalizePrice(symbol, entry_price);
        req.type  = ORDER_TYPE_BUY_LIMIT;
        req.action= TRADE_ACTION_PENDING;
    } else {
        req.price = SymbolInfoDouble(symbol, SYMBOL_ASK);
    }

    // SL na TP
    if (sl > 0)  req.sl = NormalizePrice(symbol, sl);
    if (tp1 > 0) req.tp = NormalizePrice(symbol, tp1);

    // Validate SL kuelekea sahihi
    if (sl > 0 && req.price > 0 && sl >= req.price) {
        Print("❌ BUY SL (", sl, ") lazima iwe CHINI ya entry (", req.price, ")");
        SendError(1002, "BUY SL upande mbaya", symbol);
        return 0;
    }

    // Jaribu mara kadhaa kama inahitajika
    for (int attempt = 0; attempt < MaxRetries; attempt++) {
        req.price = SymbolInfoDouble(symbol, SYMBOL_ASK);   // Refresh price
        if (OrderSend(req, res)) {
            if (res.retcode == TRADE_RETCODE_DONE ||
                res.retcode == TRADE_RETCODE_PLACED) {
                g_total_executed++;
                Print("✅ BUY executed: ", symbol, " lot=", lot,
                      " ticket=#", res.deal, " fill=", res.price);
                SendTradeEvent(res.deal, "BUY", true, res.price);
                return res.deal;
            }
        }
        int err = (int)res.retcode;
        Print("⚠️ BUY attempt ", attempt+1, " failed: ", err,
              " - ", res.comment);
        if (err == TRADE_RETCODE_REQUOTE ||
            err == TRADE_RETCODE_PRICE_CHANGED) {
            Sleep(100);
            continue;   // Jaribu tena na price mpya
        }
        break;   // Kosa lingine — simama
    }

    SendError((int)res.retcode, "BUY imeshindwa: " + res.comment, symbol);
    SendTradeEvent(0, "BUY", false, 0, (int)res.retcode, res.comment);
    return 0;
}

// Tekeleza SELL order
ulong ExecuteSell(string symbol, double lot, double sl, double tp1,
                  double tp2, long magic, string comment, double entry_price=0) {
    if (!IsTradingAllowed(symbol, "SELL")) return 0;

    lot = ValidateLot(symbol, lot);
    if (lot <= 0) {
        SendError(1003, "Lot si sahihi: " + DoubleToString(lot,3), symbol);
        return 0;
    }

    MqlTradeRequest  req = {};
    MqlTradeResult   res = {};

    req.action       = TRADE_ACTION_DEAL;
    req.symbol       = symbol;
    req.volume       = lot;
    req.type         = ORDER_TYPE_SELL;
    req.type_filling = GetFillingMode(symbol);
    req.deviation    = MaxSlippage;
    req.magic        = magic;
    req.comment      = StringSubstr(comment, 0, 31);

    if (entry_price > 0) {
        req.price = NormalizePrice(symbol, entry_price);
        req.type  = ORDER_TYPE_SELL_LIMIT;
        req.action= TRADE_ACTION_PENDING;
    } else {
        req.price = SymbolInfoDouble(symbol, SYMBOL_BID);
    }

    if (sl > 0)  req.sl = NormalizePrice(symbol, sl);
    if (tp1 > 0) req.tp = NormalizePrice(symbol, tp1);

    // Validate SL
    if (sl > 0 && req.price > 0 && sl <= req.price) {
        Print("❌ SELL SL (", sl, ") lazima iwe JUU ya entry (", req.price, ")");
        SendError(1004, "SELL SL upande mbaya", symbol);
        return 0;
    }

    for (int attempt = 0; attempt < MaxRetries; attempt++) {
        req.price = SymbolInfoDouble(symbol, SYMBOL_BID);
        if (OrderSend(req, res)) {
            if (res.retcode == TRADE_RETCODE_DONE ||
                res.retcode == TRADE_RETCODE_PLACED) {
                g_total_executed++;
                Print("✅ SELL executed: ", symbol, " lot=", lot,
                      " ticket=#", res.deal, " fill=", res.price);
                SendTradeEvent(res.deal, "SELL", true, res.price);
                return res.deal;
            }
        }
        int err = (int)res.retcode;
        Print("⚠️ SELL attempt ", attempt+1, " failed: ", err);
        if (err == TRADE_RETCODE_REQUOTE ||
            err == TRADE_RETCODE_PRICE_CHANGED) {
            Sleep(100);
            continue;
        }
        break;
    }

    SendError((int)res.retcode, "SELL imeshindwa: " + res.comment, symbol);
    SendTradeEvent(0, "SELL", false, 0, (int)res.retcode, res.comment);
    return 0;
}

// Funga position kwa ticket
bool ExecuteClose(ulong ticket, double lot=0) {
    if (!AllowClose) return false;
    if (!PositionSelectByTicket(ticket)) {
        SendError(2001, "Position #" + IntegerToString(ticket) + " haipatikani", "");
        return false;
    }

    string sym      = PositionGetString (POSITION_SYMBOL);
    int    pos_type = (int)PositionGetInteger(POSITION_TYPE);
    double pos_vol  = PositionGetDouble (POSITION_VOLUME);
    double close_vol= (lot > 0 && lot < pos_vol) ? lot : pos_vol;
    close_vol       = ValidateLot(sym, close_vol);

    MqlTradeRequest req = {};
    MqlTradeResult  res = {};

    req.action       = TRADE_ACTION_DEAL;
    req.position     = ticket;
    req.symbol       = sym;
    req.volume       = close_vol;
    req.type         = (pos_type == POSITION_TYPE_BUY)
                       ? ORDER_TYPE_SELL : ORDER_TYPE_BUY;
    req.type_filling = GetFillingMode(sym);
    req.price        = (pos_type == POSITION_TYPE_BUY)
                       ? SymbolInfoDouble(sym, SYMBOL_BID)
                       : SymbolInfoDouble(sym, SYMBOL_ASK);
    req.deviation    = MaxSlippage;
    req.magic        = PositionGetInteger(POSITION_MAGIC);
    req.comment      = "NanoBot_Close";

    for (int attempt = 0; attempt < MaxRetries; attempt++) {
        req.price = (pos_type == POSITION_TYPE_BUY)
                    ? SymbolInfoDouble(sym, SYMBOL_BID)
                    : SymbolInfoDouble(sym, SYMBOL_ASK);
        if (OrderSend(req, res)) {
            if (res.retcode == TRADE_RETCODE_DONE) {
                g_total_executed++;
                double profit = PositionGetDouble(POSITION_PROFIT);
                Print("✅ CLOSE: #", ticket, " ", sym, " lot=", close_vol,
                      " profit=", DoubleToString(profit, 2));
                SendTradeEvent(ticket, "CLOSE", true, res.price);
                return true;
            }
        }
        if ((int)res.retcode == TRADE_RETCODE_REQUOTE) {
            Sleep(100);
            continue;
        }
        break;
    }

    SendError((int)res.retcode, "CLOSE imeshindwa: " + res.comment,
              IntegerToString(ticket));
    SendTradeEvent(ticket, "CLOSE", false, 0, (int)res.retcode, res.comment);
    return false;
}

// Funga positions zote (au kwa symbol maalum)
int ExecuteCloseAll(string symbol="") {
    int closed = 0;
    int total  = PositionsTotal();
    for (int i = total - 1; i >= 0; i--) {
        ulong ticket = PositionGetTicket(i);
        if (ticket == 0) continue;
        if (!PositionSelectByTicket(ticket)) continue;

        // Filter kwa symbol kama imewekwa
        if (symbol != "" && PositionGetString(POSITION_SYMBOL) != symbol)
            continue;

        // Filter kwa NanoBot magic kama inahitajika
        if (UseOnlyMagicOrders && !IsNanoBotPosition(ticket))
            continue;

        if (ExecuteClose(ticket)) closed++;
        Sleep(50);  // Pause ndogo kati ya orders
    }
    Print("CloseAll: imefunga positions ", closed);
    return closed;
}

// Badilisha SL/TP ya position
bool ExecuteModify(ulong ticket, double new_sl, double new_tp) {
    if (!PositionSelectByTicket(ticket)) {
        SendError(3001, "Modify: Position #" + IntegerToString(ticket) + " haipatikani", "");
        return false;
    }

    string sym = PositionGetString(POSITION_SYMBOL);

    MqlTradeRequest req = {};
    MqlTradeResult  res = {};

    req.action   = TRADE_ACTION_SLTP;
    req.position = ticket;
    req.symbol   = sym;

    if (new_sl > 0) req.sl = NormalizePrice(sym, new_sl);
    if (new_tp > 0) req.tp = NormalizePrice(sym, new_tp);

    if (!OrderSend(req, res)) {
        SendError((int)res.retcode,
                  "MODIFY imeshindwa: " + res.comment,
                  IntegerToString(ticket));
        return false;
    }
    if (res.retcode == TRADE_RETCODE_DONE) {
        if (DebugMode)
            Print("✅ MODIFY #", ticket, " SL=", new_sl, " TP=", new_tp);
        SendTradeEvent(ticket, "MODIFY", true);
        return true;
    }
    return false;
}

//+------------------------------------------------------------------+
//|  COMMAND PROCESSOR — Python → EA                                 |
//+------------------------------------------------------------------+

void ProcessCommand(string json) {
    if (DebugMode) Print("CMD RECV: ", StringSubstr(json, 0, 200));
    g_total_received++;

    string action = JsonGetStr(json, "action");
    if (action == "") action = JsonGetStr(json, "type");
    StringToUpper(action);

    // ── PING ──────────────────────────────────────────────────────────
    if (action == CMD_PING || action == "PING") {
        SendHeartbeat();
        return;
    }

    // ── GET_ACCOUNT ────────────────────────────────────────────────────
    if (action == CMD_GET_ACCOUNT) {
        SendAccountInfo();
        return;
    }

    // ── GET_POSITIONS ──────────────────────────────────────────────────
    if (action == CMD_GET_POSITIONS) {
        SendAllPositions();
        return;
    }

    // ── BUY ────────────────────────────────────────────────────────────
    if (action == CMD_BUY) {
        string symbol  = JsonGetStr(json, "symbol");
        double lot     = JsonGetDbl(json, "lot");
        double sl      = JsonGetDbl(json, "sl");
        double tp1     = JsonGetDbl(json, "tp1");
        double tp2     = JsonGetDbl(json, "tp2");
        double entry   = JsonGetDbl(json, "entry_price");
        long   magic   = JsonGetLng(json, "magic");
        string comment = JsonGetStr(json, "comment");

        if (symbol == "" || lot <= 0) {
            SendError(4001, "BUY: symbol au lot si sahihi", json);
            return;
        }
        if (magic == 0) magic = 140001;
        if (comment == "") comment = "NanoBot_BUY";

        ulong ticket = ExecuteBuy(symbol, lot, sl, tp1, tp2,
                                   magic, comment, entry);
        if (ticket > 0) {
            SendPositionUpdate(ticket);  // Tuma position info
        }
        return;
    }

    // ── SELL ───────────────────────────────────────────────────────────
    if (action == CMD_SELL) {
        string symbol  = JsonGetStr(json, "symbol");
        double lot     = JsonGetDbl(json, "lot");
        double sl      = JsonGetDbl(json, "sl");
        double tp1     = JsonGetDbl(json, "tp1");
        double tp2     = JsonGetDbl(json, "tp2");
        double entry   = JsonGetDbl(json, "entry_price");
        long   magic   = JsonGetLng(json, "magic");
        string comment = JsonGetStr(json, "comment");

        if (symbol == "" || lot <= 0) {
            SendError(4002, "SELL: symbol au lot si sahihi", json);
            return;
        }
        if (magic  == 0) magic   = 140001;
        if (comment == "") comment = "NanoBot_SELL";

        ulong ticket = ExecuteSell(symbol, lot, sl, tp1, tp2,
                                    magic, comment, entry);
        if (ticket > 0) {
            SendPositionUpdate(ticket);
        }
        return;
    }

    // ── CLOSE ──────────────────────────────────────────────────────────
    if (action == CMD_CLOSE) {
        long   ticket = JsonGetLng(json, "ticket");
        double lot    = JsonGetDbl(json, "lot");

        if (ticket <= 0) {
            SendError(4003, "CLOSE: ticket si sahihi", json);
            return;
        }
        ExecuteClose((ulong)ticket, lot);
        return;
    }

    // ── CLOSE_ALL ──────────────────────────────────────────────────────
    if (action == CMD_CLOSE_ALL) {
        string symbol = JsonGetStr(json, "symbol");
        int closed    = ExecuteCloseAll(symbol);
        Print("CloseAll: ", closed, " positions zimefungwa");
        return;
    }

    // ── MODIFY ─────────────────────────────────────────────────────────
    if (action == CMD_MODIFY || action == CMD_SET_SL || action == CMD_SET_TP) {
        long   ticket = JsonGetLng(json, "ticket");
        double new_sl = JsonGetDbl(json, "sl");
        double new_tp = JsonGetDbl(json, "tp1");

        if (action == CMD_SET_SL) new_tp = 0;
        if (action == CMD_SET_TP) new_sl = 0;

        if (ticket <= 0) {
            SendError(4004, "MODIFY: ticket si sahihi", json);
            return;
        }
        ExecuteModify((ulong)ticket, new_sl, new_tp);
        return;
    }

    // Amri isiyojulikana
    if (DebugMode)
        Print("⚠️ Amri isiyojulikana: ", action);
}

// Soma na tekeleza commands kutoka Python
void ReadCommands() {
    ZmqMsg msg;
    // Soma hadi queue iwe tupu (non-blocking)
    while (g_pull.recv(msg, ZMQ_DONTWAIT)) {
        string json = msg.getData();
        if (json != "") {
            ProcessCommand(json);
        }
    }
}

// Jibu RPC queries kutoka Python
void HandleRPC() {
    ZmqMsg req_msg;
    if (!g_rep.recv(req_msg, ZMQ_DONTWAIT)) return;

    string req    = req_msg.getData();
    string method = JsonGetStr(req, "method");
    StringToUpper(method);

    string reply  = "";

    if (method == "PING") {
        reply = JsonWrap(
            JsonStr("status",     "PONG")          + "," +
            JsonStr("account_id", g_account_id)    + "," +
            JsonInt("time",       TimeCurrent())
        );
    } else if (method == "GET_STATUS") {
        double balance = AccountInfoDouble(ACCOUNT_BALANCE);
        double equity  = AccountInfoDouble(ACCOUNT_EQUITY);
        reply = JsonWrap(
            JsonStr ("status",      "RUNNING")         + "," +
            JsonStr ("account_id",  g_account_id)      + "," +
            JsonStr ("ea_version",  EA_VERSION)        + "," +
            JsonNum ("balance",     balance,  2)       + "," +
            JsonNum ("equity",      equity,   2)       + "," +
            JsonInt ("positions",   PositionsTotal())  + "," +
            JsonInt ("sent",        g_total_sent)      + "," +
            JsonInt ("received",    g_total_received)  + "," +
            JsonInt ("executed",    g_total_executed)  + "," +
            JsonInt ("errors",      g_errors)          + "," +
            JsonBool("daily_limit", g_daily_limit_hit)
        );
    } else {
        reply = JsonWrap(
            JsonStr("error", "Method haijulikani: " + method)
        );
    }

    ZmqMsg rep_msg(reply);
    g_rep.send(rep_msg);
}

//+------------------------------------------------------------------+
//|  DATA SENDING — OHLCV Monitoring                                 |
//+------------------------------------------------------------------+

void CheckAndSendNewBars() {
    if (!SendOHLCV) return;

    string symbol = Symbol();
    for (int i = 0; i < g_tf_count; i++) {
        ENUM_TIMEFRAMES tf  = TFFromString(g_timeframes[i]);
        datetime bar_open   = iTime(symbol, tf, 0);

        if (bar_open > g_last_bar_times[i]) {
            g_last_bar_times[i] = bar_open;
            SendOHLCVBar(symbol, g_timeframes[i]);
        }
    }
}

//+------------------------------------------------------------------+
//|  DAILY LOSS GUARD                                                |
//+------------------------------------------------------------------+

void CheckDailyLossLimit() {
    if (g_day_start_balance <= 0) return;

    double current_equity = AccountInfoDouble(ACCOUNT_EQUITY);
    double floating_pnl   = AccountInfoDouble(ACCOUNT_PROFIT);
    double daily_loss     = g_day_start_balance - current_equity;
    double loss_pct       = daily_loss / g_day_start_balance * 100.0;

    if (loss_pct >= MaxDailyLossPct && !g_daily_limit_hit) {
        g_daily_limit_hit = true;
        Print("🚨 DAILY LOSS LIMIT! loss=", DoubleToString(loss_pct,2),
              "% >= ", MaxDailyLossPct, "%");
        Print("   Balance: ", g_day_start_balance, " → ", current_equity);

        // Tuma arifa kwa Python
        SendError(9001,
                  "DAILY_LOSS_LIMIT: " + DoubleToString(loss_pct,2) + "% hit",
                  DoubleToString(current_equity,2));
    }

    // Reset kwa siku mpya
    static datetime last_date = 0;
    MqlDateTime today;
    TimeToStruct(TimeCurrent(), today);
    datetime today_start = StringToTime(
        IntegerToString(today.year) + "." +
        (today.mon < 10 ? "0" : "") + IntegerToString(today.mon) + "." +
        (today.day < 10 ? "0" : "") + IntegerToString(today.day)
    );
    if (today_start != last_date) {
        last_date            = today_start;
        g_day_start_balance  = AccountInfoDouble(ACCOUNT_BALANCE);
        g_daily_limit_hit    = false;
        Print("📅 Siku mpya — balance: ", g_day_start_balance);
    }
}

//+------------------------------------------------------------------+
//|  EA LIFECYCLE                                                    |
//+------------------------------------------------------------------+

int OnInit() {
    Print("═══════════════════════════════════════════════════");
    Print(" NanoBot AI EA — v", EA_VERSION);
    Print(" MetaTrader 5 Bridge EA");
    Print("═══════════════════════════════════════════════════");

    // Detect account
    g_account_id = DetectAccountID();
    Print("Account ID: ", g_account_id);
    Print("Broker    : ", g_broker_name);
    Print("Login     : ", AccountInfoInteger(ACCOUNT_LOGIN));
    Print("Balance   : ", AccountInfoDouble(ACCOUNT_BALANCE));
    Print("Is Demo   : ",
          AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_DEMO);

    // Parse timeframes
    ParseTimeframes();
    Print("Timeframes: ", Timeframes, " (", g_tf_count, " TFs)");

    // Initialize ZeroMQ
    if (!InitSockets()) {
        Print("❌ Imeshindwa kuanzisha ZeroMQ — angalia ports na Python server");
        return INIT_FAILED;
    }

    // Set initial values
    g_day_start_balance = AccountInfoDouble(ACCOUNT_BALANCE);
    g_max_daily_loss    = g_day_start_balance * MaxDailyLossPct / 100.0;
    g_last_heartbeat    = TimeCurrent();
    g_last_acct_info    = TimeCurrent();

    // Tuma taarifa za kuanza kwa Python
    SendAccountInfo();
    Sleep(100);
    SendHeartbeat();
    Sleep(100);
    SendAllPositions();

    // Timer kwa periodic tasks (sekunde 1)
    EventSetTimer(1);

    Print("✅ NanoBot EA imeanza vizuri!");
    Print("   Inasubiri commands kutoka Python...");
    Print("═══════════════════════════════════════════════════");

    return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) {
    EventKillTimer();

    // Tuma taarifa ya kuzimika
    string msg = JsonWrap(
        JsonStr ("type",       MSG_STATUS)      + "," +
        JsonStr ("account_id", g_account_id)    + "," +
        JsonStr ("status",     "STOPPED")       + "," +
        JsonInt ("reason",     reason)          + "," +
        JsonInt ("time",       TimeCurrent())
    );
    SendMessage(msg);
    Sleep(200);

    CloseSockets();

    Print("NanoBot EA imesimama. Sababu: ", reason);
}

void OnTick() {
    // Angalia commands kutoka Python
    ReadCommands();

    // Tuma tick data
    if (SendTicks) {
        SendTick(Symbol());
    }

    // Angalia bars mpya
    CheckAndSendNewBars();
}

void OnTimer() {
    // Angalia commands tena (kwa safety)
    ReadCommands();

    // Jibu RPC queries
    HandleRPC();

    // Heartbeat
    if (TimeCurrent() - g_last_heartbeat >= HeartbeatSec) {
        SendHeartbeat();
    }

    // Account info
    if (TimeCurrent() - g_last_acct_info >= AccountInfoSec) {
        SendAccountInfo();
    }

    // Daily loss check
    CheckDailyLossLimit();
}

void OnTradeTransaction(
    const MqlTradeTransaction& trans,
    const MqlTradeRequest&     request,
    const MqlTradeResult&      result
) {
    // Angalia transactions muhimu
    if (trans.type == TRADE_TRANSACTION_DEAL_ADD) {
        ulong ticket = trans.deal;
        if (ticket > 0) {
            Sleep(100);  // Subiri kidogo hadi position iandikwe
            // Tuma update kama ni position ya NanoBot
            if (HistoryDealSelect(ticket)) {
                long magic = HistoryDealGetInteger(ticket, DEAL_MAGIC);
                if (!UseOnlyMagicOrders || (magic >= 130001 && magic <= 142999)) {
                    // Tuma deal event
                    string sym    = HistoryDealGetString (ticket, DEAL_SYMBOL);
                    double profit = HistoryDealGetDouble (ticket, DEAL_PROFIT);
                    double price  = HistoryDealGetDouble (ticket, DEAL_PRICE);
                    long   entry  = HistoryDealGetInteger(ticket, DEAL_ENTRY);

                    string action = "TRADE";
                    if (entry == DEAL_ENTRY_IN)  action = "OPENED";
                    if (entry == DEAL_ENTRY_OUT) action = "CLOSED";

                    string event_msg = JsonWrap(
                        JsonStr ("type",       MSG_TRADE_EVENT) + "," +
                        JsonStr ("account_id", g_account_id)    + "," +
                        JsonInt ("ticket",     (long)ticket)    + "," +
                        JsonStr ("symbol",     sym)             + "," +
                        JsonStr ("action",     action)          + "," +
                        JsonBool("success",    true)            + "," +
                        JsonNum ("fill_price", price,  8)       + "," +
                        JsonNum ("profit",     profit, 2)       + "," +
                        JsonInt ("magic",      magic)           + "," +
                        JsonInt ("time",       TimeCurrent())
                    );
                    SendMessage(event_msg);
                }
            }
        }
    }

    // Angalia positions zilizofungwa
    if (trans.type == TRADE_TRANSACTION_HISTORY_ADD) {
        if (PositionsTotal() != PositionsTotal()) {
            SendAllPositions();
        }
    }
}

//+------------------------------------------------------------------+
//|  STATUS DISPLAY (Chart comment)                                  |
//+------------------------------------------------------------------+

void OnChartEvent(const int id, const long& lparam,
                  const double& dparam, const string& sparam) {
    // Ignore chart events — tumia kwa display tu
}

// Chagua kupiga comment kwenye chart kila sekunde
void UpdateChartComment() {
    string connected  = g_connected ? "✅ CONNECTED" : "❌ DISCONNECTED";
    double balance    = AccountInfoDouble(ACCOUNT_BALANCE);
    double equity     = AccountInfoDouble(ACCOUNT_EQUITY);
    int    positions  = PositionsTotal();
    string daily_stat = g_daily_limit_hit ? " ⚠️LIMIT" : "";

    string comment_text =
        "🤖 NanoBot AI EA v" + EA_VERSION + "\n" +
        "━━━━━━━━━━━━━━━━━━━━━\n" +
        "Account  : " + g_account_id + "\n" +
        "Python   : " + connected + "\n" +
        "Balance  : $" + DoubleToString(balance, 2) + daily_stat + "\n" +
        "Equity   : $" + DoubleToString(equity, 2) + "\n" +
        "Positions: " + IntegerToString(positions) + "\n" +
        "━━━━━━━━━━━━━━━━━━━━━\n" +
        "Sent     : " + IntegerToString(g_total_sent) + "\n" +
        "Received : " + IntegerToString(g_total_received) + "\n" +
        "Executed : " + IntegerToString(g_total_executed) + "\n" +
        "Errors   : " + IntegerToString(g_errors);

    Comment(comment_text);
}
//+------------------------------------------------------------------+
//|  END OF EA                                                       |
//+------------------------------------------------------------------+
