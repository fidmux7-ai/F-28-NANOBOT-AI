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
//|  NanoBot_EA_MT4.mq4                                              |
//|  Version  : 1.0.0                                                |
//|  Tarehe   : 2026                                                 |
//|  Platform : MetaTrader 4 — UNIVERSAL BROKER                      |
//|                                                                  |
//|  EA HILI LINAFANYA KAZI NA BROKER YOYOTE YA MT4:                 |
//|    ✅ Exness MT4                                                  |
//|    ✅ Deriv MT4                                                   |
//|    ✅ IC Markets MT4                                              |
//|    ✅ FBS, XM, HotForex, Pepperstone...                          |
//|    ✅ Broker yoyote inayotumia MetaTrader 4                       |
//|                                                                  |
//|  TOFAUTI NA MT5 EA:                                              |
//|  ┌────────────────────────────────────────────────────────────┐  |
//|  │  MT4 haina OrderSend() mpya — inatumia ile ya zamani       │  |
//|  │  MT4 haina positions — inatumia orders                     │  |
//|  │  MT4 inahitaji winuser32.dll au ZeroMQ DLL tofauti        │  |
//|  │  MT4 ina Digits() tofauti na MarketInfo()                  │  |
//|  └────────────────────────────────────────────────────────────┘  |
//|                                                                  |
//|  MAWASILIANO — ZeroMQ Sockets (DWX Connect style):              |
//|  ┌────────────────────────────────────────────────────────────┐  |
//|  │  PUSH (EA→Python) : Port DataPort  → OHLCV, ticks         │  |
//|  │  PULL (Python→EA) : Port CmdPort  → Commands              │  |
//|  │  SUB  (Python→EA) : Port SignalPort→ Broadcast            │  |
//|  │  REP  (EA↔Python) : Port RpcPort  → Status               │  |
//|  └────────────────────────────────────────────────────────────┘  |
//|                                                                  |
//|  PORTS DEFAULT (zinaweza kubadilishwa):                          |
//|    DataPort   = 32788  (EA→Python)                               |
//|    CmdPort    = 32789  (Python→EA)                               |
//|    SignalPort = 32790  (Broadcast)                               |
//|    RpcPort    = 32791  (RPC)                                     |
//|                                                                  |
//|  MAHITAJI:                                                       |
//|    1. libzmq.dll + mql4zmq.dll kwenye MT4\MQL4\Libraries\       |
//|       Pakua: https://github.com/dingmaotu/mql-zmq (MT4 version) |
//|       AU: Mqlzmq.dll kutoka DWX Connect project                  |
//|    2. Tools → Options → Expert Advisors:                         |
//|       ✅ Allow DLL imports                                        |
//|       ✅ Allow Automated Trading                                  |
//|    3. Python BRIDGE_SERVER.py iwe ikiendesha                     |
//|                                                                  |
//+------------------------------------------------------------------+

#property copyright   "NanoBot AI"
#property version     "1.00"
#property description "NanoBot AI Bridge EA — Universal MT4 (Any Broker)"
#property strict

//+------------------------------------------------------------------+
//|  IMPORTS — ZeroMQ Library (MT4 version)                          |
//+------------------------------------------------------------------+
#include <Zmq/Zmq.mqh>

//+------------------------------------------------------------------+
//|  INPUT PARAMETERS                                                |
//+------------------------------------------------------------------+

//--- Account Identity
input string   AccountLabel       = "MT4_ACCOUNT"; // Jina la akaunti hii kwa Python
input string   BrokerName         = "AUTO";         // AUTO=detect, au weka jina

//--- ZeroMQ Ports
input int      DataPort           = 32788;    // PUSH: EA→Python  (default MT4 range)
input int      CmdPort            = 32789;    // PULL: Python→EA
input int      SignalPort         = 32790;    // SUB:  Python broadcast
input int      RpcPort            = 32791;    // REP:  Status queries

//--- Data Sending
input bool     SendTicks          = true;     // Tuma ticks za wakati halisi
input bool     SendOHLCV          = true;     // Tuma bars mpya
input string   Timeframes         = "M5,M15,H1,H4,D1";  // TFs za kutuma
input int      TickSendInterval   = 1;        // Tuma tick kila N ticks (1=kila tick)

//--- Order Execution
input bool     AllowBuy           = true;
input bool     AllowSell          = true;
input bool     AllowClose         = true;
input double   MaxLot             = 5.0;
input double   MinLot             = 0.001;
input int      MaxSlippage        = 30;       // Slippage kwa points
input int      MaxRetries         = 3;
input int      MagicNumber        = 140001;   // Default magic (kama Python hatumii)

//--- Safety
input double   MaxDailyLossPct    = 5.0;      // % hasara ya siku → simama
input bool     EmergencyStop      = false;    // Zuia orders zote
input bool     UseOnlyMagicOrders = true;     // Simamia NanoBot orders tu

//--- Heartbeat
input int      HeartbeatSec       = 10;
input int      AccountInfoSec     = 30;

//--- Debug
input bool     DebugMode          = false;

//+------------------------------------------------------------------+
//|  CONSTANTS                                                       |
//+------------------------------------------------------------------+
#define EA_VERSION    "1.0.0"
#define EA_NAME       "NanoBot_EA_MT4"
#define ZMQ_HOST      "tcp://localhost:"

// Message types
#define MSG_TICK      "TICK"
#define MSG_OHLCV     "OHLCV"
#define MSG_HEARTBEAT "HEARTBEAT"
#define MSG_TRADE     "TRADE_EVENT"
#define MSG_ACCOUNT   "ACCOUNT_INFO"
#define MSG_ORDER     "POSITION"
#define MSG_ERROR     "ERROR"
#define MSG_STATUS    "STATUS"

// Command types
#define CMD_BUY       "BUY"
#define CMD_SELL      "SELL"
#define CMD_CLOSE     "CLOSE"
#define CMD_CLOSE_ALL "CLOSE_ALL"
#define CMD_MODIFY    "MODIFY"
#define CMD_SET_SL    "SET_SL"
#define CMD_SET_TP    "SET_TP"
#define CMD_PING      "PING"
#define CMD_GET_POS   "GET_POSITIONS"
#define CMD_GET_ACCT  "GET_ACCOUNT"

// NanoBot magic range
#define MAGIC_MIN     130001
#define MAGIC_MAX     149999

//+------------------------------------------------------------------+
//|  GLOBAL VARIABLES                                                |
//+------------------------------------------------------------------+

// ZeroMQ
Context  g_ctx;
Socket   g_push(g_ctx, ZMQ_PUSH);
Socket   g_pull(g_ctx, ZMQ_PULL);
Socket   g_sub (g_ctx, ZMQ_SUB);
Socket   g_rep (g_ctx, ZMQ_REP);

// State
bool     g_connected       = false;
string   g_account_id      = "";
string   g_broker_str      = "";
datetime g_last_heartbeat  = 0;
datetime g_last_acct_info  = 0;
double   g_day_start_bal   = 0.0;
bool     g_daily_limit_hit = false;
int      g_total_sent      = 0;
int      g_total_received  = 0;
int      g_total_executed  = 0;
int      g_errors          = 0;

// Timeframe tracking
string   g_tfs[];
datetime g_last_bar[];
int      g_tf_count        = 0;

// Tick throttle
int      g_tick_counter    = 0;

//+------------------------------------------------------------------+
//|  BROKER DETECTION                                                |
//+------------------------------------------------------------------+

string DetectBroker() {
    string company = AccountCompany();
    string server  = AccountServer();

    if (BrokerName != "AUTO" && BrokerName != "")
        return BrokerName;

    string comp_lo = company;
    StringToLower(comp_lo);

    if (StringFind(comp_lo, "exness")   >= 0) return "EXNESS";
    if (StringFind(comp_lo, "deriv")    >= 0) return "DERIV";
    if (StringFind(comp_lo, "binary")   >= 0) return "DERIV";
    if (StringFind(comp_lo, "ic market")>= 0) return "ICMarkets";
    if (StringFind(comp_lo, "xm")       >= 0) return "XM";
    if (StringFind(comp_lo, "fbs")      >= 0) return "FBS";
    if (StringFind(comp_lo, "hotforex") >= 0) return "HotForex";
    if (StringFind(comp_lo, "pepper")   >= 0) return "Pepperstone";
    if (StringFind(comp_lo, "admiral")  >= 0) return "Admirals";
    if (StringFind(comp_lo, "fp market")>= 0) return "FPMarkets";
    if (StringFind(comp_lo, "axiory")   >= 0) return "Axiory";
    if (StringFind(comp_lo, "oanda")    >= 0) return "OANDA";

    // Jaribu kutoka server name
    if (server != "") return StringSubstr(server, 0, 10);

    return "UNKNOWN_MT4";
}

string BuildAccountID() {
    // Tumia AccountLabel au tengeneza kutoka broker + login
    if (AccountLabel != "MT4_ACCOUNT" && AccountLabel != "")
        return AccountLabel;

    return g_broker_str + "_MT4_" + IntegerToString(AccountNumber());
}

//+------------------------------------------------------------------+
//|  TIMEFRAME HELPERS — MT4 style                                   |
//+------------------------------------------------------------------+

int TFFromStr(string tf) {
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

string TFToStr(int tf) {
    switch (tf) {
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
    string arr[];
    int n = StringSplit(Timeframes, ',', arr);
    ArrayResize(g_tfs,      n);
    ArrayResize(g_last_bar, n);
    g_tf_count = 0;
    for (int i = 0; i < n; i++) {
        string tf = arr[i];
        StringTrimLeft(tf);
        StringTrimRight(tf);
        if (tf != "") {
            g_tfs[g_tf_count]      = tf;
            g_last_bar[g_tf_count] = 0;
            g_tf_count++;
        }
    }
}

//+------------------------------------------------------------------+
//|  JSON HELPERS                                                    |
//+------------------------------------------------------------------+

string Js (string k, string v)        { return "\""+k+"\":\""+v+"\""; }
string Ji (string k, long   v)        { return "\""+k+"\":"+IntegerToString(v); }
string Jd (string k, double v, int d) { return "\""+k+"\":"+DoubleToString(v,d); }
string Jb (string k, bool   v)        { return "\""+k+"\":"+(v?"true":"false"); }
string Jw (string body)               { return "{"+body+"}"; }

// Parse JSON value (simple, no deep nesting)
string JsGet(string json, string key) {
    string search = "\"" + key + "\":\"";
    int pos = StringFind(json, search);
    if (pos < 0) return "";
    pos += StringLen(search);
    int end = StringFind(json, "\"", pos);
    if (end < 0) return "";
    return StringSubstr(json, pos, end - pos);
}

double JdGet(string json, string key) {
    string search = "\"" + key + "\":";
    int pos = StringFind(json, search);
    if (pos < 0) return 0.0;
    pos += StringLen(search);
    if (StringGetCharacter(json, pos) == '"') pos++;
    int end = pos;
    while (end < StringLen(json)) {
        ushort c = StringGetCharacter(json, end);
        if (c==',' || c=='}' || c=='"') break;
        end++;
    }
    return StringToDouble(StringSubstr(json, pos, end - pos));
}

long JiGet(string json, string key) { return (long)JdGet(json, key); }

bool JbGet(string json, string key) {
    string s = "\"" + key + "\":";
    int pos  = StringFind(json, s);
    if (pos < 0) return false;
    pos += StringLen(s);
    return StringFind(StringSubstr(json, pos, 5), "true") >= 0;
}

//+------------------------------------------------------------------+
//|  ZeroMQ — SOCKET INIT                                            |
//+------------------------------------------------------------------+

bool InitSockets() {
    Print("NanoBot MT4 EA: Inaanzisha ZeroMQ sockets...");
    Print("  Account ID : ", g_account_id);
    Print("  Broker     : ", g_broker_str);
    Print("  PUSH port  : ", DataPort,   " (EA→Python)");
    Print("  PULL port  : ", CmdPort,    " (Python→EA)");
    Print("  SUB  port  : ", SignalPort, " (Broadcast)");
    Print("  REP  port  : ", RpcPort,    " (RPC)");

    // PUSH — tuma data kwa Python
    g_push.setLinger(0);
    g_push.setSendHighWaterMark(5000);
    if (!g_push.connect(ZMQ_HOST + IntegerToString(DataPort))) {
        Print("❌ PUSH socket imeshindwa kuunganika: ", DataPort);
        return false;
    }
    Print("✅ PUSH imeunganika: ", DataPort);

    // PULL — pata commands kutoka Python
    g_pull.setLinger(0);
    g_pull.setReceiveHighWaterMark(5000);
    g_pull.setReceiveTimeout(0);
    if (!g_pull.connect(ZMQ_HOST + IntegerToString(CmdPort))) {
        Print("❌ PULL socket imeshindwa: ", CmdPort);
        return false;
    }
    Print("✅ PULL imeunganika: ", CmdPort);

    // SUB — sikiliza broadcast
    g_sub.setLinger(0);
    g_sub.setReceiveTimeout(0);
    g_sub.connect(ZMQ_HOST + IntegerToString(SignalPort));
    g_sub.subscribe("");
    Print("✅ SUB imeunganika: ", SignalPort);

    // REP — jibu maswali
    g_rep.setLinger(0);
    g_rep.setReceiveTimeout(0);
    g_rep.connect(ZMQ_HOST + IntegerToString(RpcPort));
    Print("✅ REP imeunganika: ", RpcPort);

    g_connected = true;
    Print("✅ ZeroMQ sockets zote zimeanzishwa!");
    return true;
}

void CloseSockets() {
    g_push.disconnect(ZMQ_HOST + IntegerToString(DataPort));
    g_pull.disconnect(ZMQ_HOST + IntegerToString(CmdPort));
    g_sub.disconnect(ZMQ_HOST  + IntegerToString(SignalPort));
    g_rep.disconnect(ZMQ_HOST  + IntegerToString(RpcPort));
    g_ctx.shutdown();
    g_ctx.destroy();
    g_connected = false;
    Print("Sockets zimefungwa");
}

//+------------------------------------------------------------------+
//|  SENDING — EA → Python                                           |
//+------------------------------------------------------------------+

bool Send(string msg) {
    if (!g_connected) return false;
    ZmqMsg zmsg(msg);
    if (g_push.send(zmsg, true)) {
        g_total_sent++;
        if (DebugMode) Print("SENT: ", StringSubstr(msg, 0, 100));
        return true;
    }
    return false;
}

void SendTick(string symbol) {
    double bid    = MarketInfo(symbol, MODE_BID);
    double ask    = MarketInfo(symbol, MODE_ASK);
    double spread = MarketInfo(symbol, MODE_SPREAD);
    long   volume = (long)iVolume(symbol, 0, 0);
    int    digits = (int)MarketInfo(symbol, MODE_DIGITS);

    string msg = Jw(
        Js("type",       MSG_TICK)         + "," +
        Js("symbol",     symbol)           + "," +
        Js("account_id", g_account_id)     + "," +
        Jd("bid",        bid,     digits)  + "," +
        Jd("ask",        ask,     digits)  + "," +
        Jd("last",       (bid+ask)/2.0, digits) + "," +
        Ji("volume",     volume)           + "," +
        Ji("time",       TimeCurrent())    + "," +
        Jd("spread",     spread/10.0, 2)
    );
    Send(msg);
}

void SendBar(string symbol, string tf_str) {
    int tf     = TFFromStr(tf_str);
    int digits = (int)MarketInfo(symbol, MODE_DIGITS);

    double o = iOpen  (symbol, tf, 1);
    double h = iHigh  (symbol, tf, 1);
    double l = iLow   (symbol, tf, 1);
    double c = iClose (symbol, tf, 1);
    long   v = (long)iVolume(symbol, tf, 1);
    long   t = (long)iTime  (symbol, tf, 1);

    string msg = Jw(
        Js("type",       MSG_OHLCV)       + "," +
        Js("symbol",     symbol)          + "," +
        Js("timeframe",  tf_str)          + "," +
        Js("account_id", g_account_id)    + "," +
        Jd("open",       o, digits)       + "," +
        Jd("high",       h, digits)       + "," +
        Jd("low",        l, digits)       + "," +
        Jd("close",      c, digits)       + "," +
        Ji("volume",     v)               + "," +
        Ji("spread",     (long)MarketInfo(symbol, MODE_SPREAD)) + "," +
        Ji("time",       t)
    );
    Send(msg);
}

void SendHeartbeat() {
    string msg = Jw(
        Js("type",       MSG_HEARTBEAT)   + "," +
        Js("account_id", g_account_id)    + "," +
        Js("broker",     g_broker_str)    + "," +
        Js("ea_version", EA_VERSION)      + "," +
        Ji("time",       TimeCurrent())   + "," +
        Ji("sent",       g_total_sent)    + "," +
        Ji("received",   g_total_received)+ "," +
        Ji("executed",   g_total_executed)+ "," +
        Jb("daily_limit",g_daily_limit_hit)
    );
    Send(msg);
    g_last_heartbeat = TimeCurrent();
}

void SendAccountInfo() {
    bool is_demo = AccountInfoString(ACCOUNT_COMPANY) == "" ||
                   StringFind(AccountServer(), "Demo") >= 0 ||
                   StringFind(AccountServer(), "demo") >= 0;
    // MT4 — inatumia AccountBalance(), AccountEquity(), n.k.
    string msg = Jw(
        Js("type",        MSG_ACCOUNT)                        + "," +
        Js("account_id",  g_account_id)                       + "," +
        Ji("login",       AccountNumber())                    + "," +
        Jd("balance",     AccountBalance(),      2)           + "," +
        Jd("equity",      AccountEquity(),       2)           + "," +
        Jd("margin",      AccountMargin(),       2)           + "," +
        Jd("free_margin", AccountFreeMargin(),   2)           + "," +
        Jd("margin_level",AccountInfoDouble(ACCOUNT_MARGIN_LEVEL), 2) + "," +
        Ji("leverage",    AccountLeverage())                  + "," +
        Js("currency",    AccountCurrency())                   + "," +
        Js("server",      AccountServer())                    + "," +
        Jb("is_demo",     is_demo)
    );
    Send(msg);
    g_last_acct_info = TimeCurrent();
}

// MT4: orders si positions — tumia OrderSelect()
void SendOrderUpdate(int ticket) {
    if (!OrderSelect(ticket, SELECT_BY_TICKET)) return;
    if (OrderCloseTime() > 0) return;  // Imefungwa tayari

    int    type    = OrderType();
    string dir_str = (type == OP_BUY)  ? "BUY"  :
                     (type == OP_SELL) ? "SELL" : "PENDING";

    string msg = Jw(
        Js("type",        MSG_ORDER)                          + "," +
        Js("account_id",  g_account_id)                       + "," +
        Ji("ticket",      ticket)                             + "," +
        Js("symbol",      OrderSymbol())                      + "," +
        Js("direction",   dir_str)                            + "," +
        Jd("lot",         OrderLots(),          3)            + "," +
        Jd("entry_price", OrderOpenPrice(),     8)            + "," +
        Jd("current_price",MarketInfo(OrderSymbol(), type==OP_BUY ? MODE_BID : MODE_ASK), 8) + "," +
        Jd("sl",          OrderStopLoss(),      8)            + "," +
        Jd("tp",          OrderTakeProfit(),    8)            + "," +
        Jd("profit",      OrderProfit(),        2)            + "," +
        Ji("magic",       OrderMagicNumber())                 + "," +
        Js("comment",     OrderComment())                     + "," +
        Ji("open_time",   (long)OrderOpenTime())
    );
    Send(msg);
}

void SendTradeEvent(int ticket, string action, bool success,
                    double fill_price=0, int err_code=0, string err_msg="") {
    string msg = Jw(
        Js("type",       MSG_TRADE)         + "," +
        Js("account_id", g_account_id)      + "," +
        Ji("ticket",     ticket)            + "," +
        Js("action",     action)            + "," +
        Jb("success",    success)           + "," +
        Jd("fill_price", fill_price, 8)     + "," +
        Ji("error_code", err_code)          + "," +
        Js("error_msg",  err_msg)           + "," +
        Ji("time",       TimeCurrent())
    );
    Send(msg);
}

void SendError(int code, string message, string context="") {
    string msg = Jw(
        Js("type",       MSG_ERROR)        + "," +
        Js("account_id", g_account_id)     + "," +
        Ji("code",       code)             + "," +
        Js("message",    message)          + "," +
        Js("context",    context)          + "," +
        Ji("time",       TimeCurrent())
    );
    Send(msg);
    g_errors++;
}

void SendAllOrders() {
    int total = OrdersTotal();
    for (int i = 0; i < total; i++) {
        if (!OrderSelect(i, SELECT_BY_POS)) continue;
        if (OrderCloseTime() > 0)           continue;
        int type = OrderType();
        if (type != OP_BUY && type != OP_SELL) continue;
        if (UseOnlyMagicOrders) {
            int m = OrderMagicNumber();
            if (m < MAGIC_MIN || m > MAGIC_MAX) continue;
        }
        SendOrderUpdate(OrderTicket());
    }
}

//+------------------------------------------------------------------+
//|  ORDER EXECUTION — MT4 style                                     |
//+------------------------------------------------------------------+

// Normalize price kwa broker
double NormP(string sym, double price) {
    return NormalizeDouble(price, (int)MarketInfo(sym, MODE_DIGITS));
}

// Validate lot kwa broker
double NormLot(string sym, double lot) {
    double min_lot  = MarketInfo(sym, MODE_MINLOT);
    double max_lot  = MarketInfo(sym, MODE_MAXLOT);
    double lot_step = MarketInfo(sym, MODE_LOTSTEP);

    lot = MathMax(min_lot, MathMin(max_lot, lot));
    lot = MathMax(MinLot,  MathMin(MaxLot,  lot));

    if (lot_step > 0)
        lot = MathFloor(lot / lot_step) * lot_step;

    // Digits za lot
    int lot_digits = 0;
    if (lot_step < 0.1)       lot_digits = 3;
    else if (lot_step < 1.0)  lot_digits = 2;
    else                      lot_digits = 1;

    return NormalizeDouble(lot, lot_digits);
}

bool IsTradingOK(string sym, string dir) {
    if (EmergencyStop)     return false;
    if (g_daily_limit_hit) return false;
    if (dir == "BUY"  && !AllowBuy)  return false;
    if (dir == "SELL" && !AllowSell) return false;
    if (dir == "CLOSE"&& !AllowClose)return false;
    if (!IsTradeAllowed())           return false;
    if (IsTradeContextBusy()) {
        Sleep(100);
        if (IsTradeContextBusy()) return false;
    }
    return true;
}

// ── BUY ───────────────────────────────────────────────────────────────────────
int ExecuteBuy(string sym, double lot, double sl, double tp,
               int magic, string comment, double entry=0) {

    if (!IsTradingOK(sym, "BUY")) return -1;
    lot = NormLot(sym, lot);
    if (lot <= 0) { SendError(1001, "BUY: lot si sahihi", sym); return -1; }

    // Validate SL
    double ask = MarketInfo(sym, MODE_ASK);
    if (sl > 0 && sl >= ask) {
        Print("❌ BUY SL (", sl, ") lazima iwe CHINI ya ASK (", ask, ")");
        SendError(1002, "BUY SL upande mbaya", sym);
        return -1;
    }

    double use_price = (entry > 0 && entry > 0) ? entry : ask;
    int    op_type   = (entry > 0) ? OP_BUYLIMIT : OP_BUY;

    int ticket = -1;
    for (int i = 0; i < MaxRetries; i++) {
        double price = (op_type == OP_BUY)
                       ? MarketInfo(sym, MODE_ASK)
                       : NormP(sym, entry);
        double sl_n  = (sl  > 0) ? NormP(sym, sl)  : 0;
        double tp_n  = (tp  > 0) ? NormP(sym, tp)  : 0;

        RefreshRates();
        ticket = OrderSend(sym, op_type, lot, price, MaxSlippage,
                           sl_n, tp_n, comment, magic, 0, clrGreen);
        if (ticket > 0) {
            g_total_executed++;
            double fill = OrderSelect(ticket, SELECT_BY_TICKET)
                          ? OrderOpenPrice() : price;
            Print("✅ BUY: ", sym, " lot=", lot, " ticket=#", ticket,
                  " fill=", DoubleToString(fill, (int)MarketInfo(sym, MODE_DIGITS)));
            SendTradeEvent(ticket, "BUY", true, fill);
            SendOrderUpdate(ticket);
            return ticket;
        }

        int err = GetLastError();
        Print("⚠️ BUY attempt ", i+1, " failed: err=", err);
        if (err == ERR_REQUOTE || err == ERR_PRICE_CHANGED ||
            err == ERR_OFF_QUOTES) {
            Sleep(200);
            RefreshRates();
            continue;
        }
        if (err == ERR_TRADE_CONTEXT_BUSY) { Sleep(500); continue; }
        break;
    }

    int err = GetLastError();
    string emsg = "BUY imeshindwa err=" + IntegerToString(err);
    SendError(err, emsg, sym);
    SendTradeEvent(-1, "BUY", false, 0, err, emsg);
    return -1;
}

// ── SELL ──────────────────────────────────────────────────────────────────────
int ExecuteSell(string sym, double lot, double sl, double tp,
                int magic, string comment, double entry=0) {

    if (!IsTradingOK(sym, "SELL")) return -1;
    lot = NormLot(sym, lot);
    if (lot <= 0) { SendError(1003, "SELL: lot si sahihi", sym); return -1; }

    double bid = MarketInfo(sym, MODE_BID);
    if (sl > 0 && sl <= bid) {
        Print("❌ SELL SL (", sl, ") lazima iwe JUU ya BID (", bid, ")");
        SendError(1004, "SELL SL upande mbaya", sym);
        return -1;
    }

    int op_type = (entry > 0) ? OP_SELLLIMIT : OP_SELL;

    int ticket = -1;
    for (int i = 0; i < MaxRetries; i++) {
        double price = (op_type == OP_SELL)
                       ? MarketInfo(sym, MODE_BID)
                       : NormP(sym, entry);
        double sl_n  = (sl > 0) ? NormP(sym, sl)  : 0;
        double tp_n  = (tp > 0) ? NormP(sym, tp)  : 0;

        RefreshRates();
        ticket = OrderSend(sym, op_type, lot, price, MaxSlippage,
                           sl_n, tp_n, comment, magic, 0, clrRed);
        if (ticket > 0) {
            g_total_executed++;
            double fill = OrderSelect(ticket, SELECT_BY_TICKET)
                          ? OrderOpenPrice() : price;
            Print("✅ SELL: ", sym, " lot=", lot, " ticket=#", ticket);
            SendTradeEvent(ticket, "SELL", true, fill);
            SendOrderUpdate(ticket);
            return ticket;
        }

        int err = GetLastError();
        Print("⚠️ SELL attempt ", i+1, " failed: err=", err);
        if (err == ERR_REQUOTE || err == ERR_PRICE_CHANGED ||
            err == ERR_OFF_QUOTES) {
            Sleep(200); RefreshRates(); continue;
        }
        if (err == ERR_TRADE_CONTEXT_BUSY) { Sleep(500); continue; }
        break;
    }

    int err = GetLastError();
    string emsg = "SELL imeshindwa err=" + IntegerToString(err);
    SendError(err, emsg, sym);
    SendTradeEvent(-1, "SELL", false, 0, err, emsg);
    return -1;
}

// ── CLOSE ─────────────────────────────────────────────────────────────────────
bool ExecuteClose(int ticket, double lot=0) {
    if (!AllowClose) return false;
    if (!OrderSelect(ticket, SELECT_BY_TICKET)) {
        SendError(2001, "CLOSE: Order #" + IntegerToString(ticket) + " haipatikani");
        return false;
    }
    if (OrderCloseTime() > 0) {
        SendError(2002, "CLOSE: Order #" + IntegerToString(ticket) + " imefungwa tayari");
        return false;
    }

    string sym     = OrderSymbol();
    int    type    = OrderType();
    double vol     = OrderLots();
    double close_v = (lot > 0 && lot < vol) ? NormLot(sym, lot) : vol;

    // Pending orders — zifute badala ya kufunga
    if (type == OP_BUYLIMIT  || type == OP_SELLLIMIT ||
        type == OP_BUYSTOP   || type == OP_SELLSTOP) {
        if (OrderDelete(ticket)) {
            Print("✅ Pending order #", ticket, " imefutwa");
            SendTradeEvent(ticket, "CLOSE", true);
            return true;
        }
        SendError(GetLastError(), "Delete pending imeshindwa", IntegerToString(ticket));
        return false;
    }

    // Market orders — funga
    for (int i = 0; i < MaxRetries; i++) {
        RefreshRates();
        double price = (type == OP_BUY)
                       ? MarketInfo(sym, MODE_BID)
                       : MarketInfo(sym, MODE_ASK);

        if (OrderClose(ticket, close_v, price, MaxSlippage, clrYellow)) {
            g_total_executed++;
            double profit = OrderProfit();
            Print("✅ CLOSE #", ticket, " ", sym,
                  " profit=", DoubleToString(profit, 2));
            SendTradeEvent(ticket, "CLOSE", true, price);
            return true;
        }

        int err = GetLastError();
        Print("⚠️ CLOSE attempt ", i+1, " err=", err);
        if (err == ERR_REQUOTE || err == ERR_PRICE_CHANGED) {
            Sleep(200); RefreshRates(); continue;
        }
        if (err == ERR_TRADE_CONTEXT_BUSY) { Sleep(500); continue; }
        break;
    }

    int err = GetLastError();
    SendError(err, "CLOSE imeshindwa: " + IntegerToString(err),
              IntegerToString(ticket));
    SendTradeEvent(ticket, "CLOSE", false, 0, err);
    return false;
}

// ── CLOSE ALL ─────────────────────────────────────────────────────────────────
int ExecuteCloseAll(string sym="") {
    int closed = 0;
    int total  = OrdersTotal();

    // Funga kutoka mwisho kuelekea mwanzo (order pool inabadilika)
    for (int i = total - 1; i >= 0; i--) {
        if (!OrderSelect(i, SELECT_BY_POS))  continue;
        if (OrderCloseTime() > 0)             continue;

        // Filter kwa symbol
        if (sym != "" && OrderSymbol() != sym) continue;

        // Filter kwa magic
        if (UseOnlyMagicOrders) {
            int m = OrderMagicNumber();
            if (m < MAGIC_MIN || m > MAGIC_MAX) continue;
        }

        int type = OrderType();
        if (type == OP_BUY || type == OP_SELL) {
            if (ExecuteClose(OrderTicket())) closed++;
        } else {
            // Pending — futa
            if (OrderDelete(OrderTicket())) closed++;
        }
        Sleep(100);
    }
    Print("CloseAll: ", closed, " orders zimefungwa/kufutwa");
    return closed;
}

// ── MODIFY SL/TP ──────────────────────────────────────────────────────────────
bool ExecuteModify(int ticket, double new_sl, double new_tp) {
    if (!OrderSelect(ticket, SELECT_BY_TICKET)) {
        SendError(3001, "MODIFY: Order #" + IntegerToString(ticket) + " haipatikani");
        return false;
    }
    if (OrderCloseTime() > 0) return false;

    string sym     = OrderSymbol();
    int    digits  = (int)MarketInfo(sym, MODE_DIGITS);
    double cur_sl  = OrderStopLoss();
    double cur_tp  = OrderTakeProfit();
    double use_sl  = (new_sl > 0) ? NormP(sym, new_sl) : cur_sl;
    double use_tp  = (new_tp > 0) ? NormP(sym, new_tp) : cur_tp;

    // Angalia kama kuna mabadiliko
    if (MathAbs(use_sl - cur_sl) < Point/2 &&
        MathAbs(use_tp - cur_tp) < Point/2) {
        return true;   // Hakuna mabadiliko ya kweli
    }

    for (int i = 0; i < MaxRetries; i++) {
        if (OrderModify(ticket, OrderOpenPrice(), use_sl, use_tp, 0)) {
            if (DebugMode)
                Print("✅ MODIFY #", ticket, " SL=", use_sl, " TP=", use_tp);
            SendTradeEvent(ticket, "MODIFY", true);
            return true;
        }
        int err = GetLastError();
        Print("⚠️ MODIFY err=", err);
        if (err == ERR_TRADE_CONTEXT_BUSY) { Sleep(500); continue; }
        break;
    }

    SendError(GetLastError(), "MODIFY imeshindwa", IntegerToString(ticket));
    return false;
}

//+------------------------------------------------------------------+
//|  COMMAND PROCESSOR — Python → EA                                 |
//+------------------------------------------------------------------+

void ProcessCmd(string json) {
    if (DebugMode) Print("CMD: ", StringSubstr(json, 0, 150));
    g_total_received++;

    string action = JsGet(json, "action");
    if (action == "") action = JsGet(json, "type");
    StringToUpper(action);

    // ── PING / STATUS ──────────────────────────────────────────────────────
    if (action == "PING" || action == CMD_PING) {
        SendHeartbeat(); return;
    }

    if (action == CMD_GET_ACCT) {
        SendAccountInfo(); return;
    }

    if (action == CMD_GET_POS) {
        SendAllOrders(); return;
    }

    // ── BUY ────────────────────────────────────────────────────────────────
    if (action == CMD_BUY) {
        string sym    = JsGet(json, "symbol");
        double lot    = JdGet(json, "lot");
        double sl     = JdGet(json, "sl");
        double tp1    = JdGet(json, "tp1");
        double tp2    = JdGet(json, "tp2");
        double entry  = JdGet(json, "entry_price");
        int    magic  = (int)JiGet(json, "magic");
        string cmt    = JsGet(json, "comment");

        if (sym == "" || lot <= 0) {
            SendError(4001, "BUY: symbol/lot si sahihi", json); return;
        }
        if (magic == 0) magic = MagicNumber;
        if (cmt   == "") cmt  = "NB_BUY";

        // MT4: inatumia TP1 kama TP (TP2 itashughulikiwa na Python)
        ExecuteBuy(sym, lot, sl, tp1, magic, StringSubstr(cmt,0,25), entry);
        return;
    }

    // ── SELL ───────────────────────────────────────────────────────────────
    if (action == CMD_SELL) {
        string sym    = JsGet(json, "symbol");
        double lot    = JdGet(json, "lot");
        double sl     = JdGet(json, "sl");
        double tp1    = JdGet(json, "tp1");
        double entry  = JdGet(json, "entry_price");
        int    magic  = (int)JiGet(json, "magic");
        string cmt    = JsGet(json, "comment");

        if (sym == "" || lot <= 0) {
            SendError(4002, "SELL: symbol/lot si sahihi", json); return;
        }
        if (magic == 0) magic = MagicNumber;
        if (cmt   == "") cmt  = "NB_SELL";

        ExecuteSell(sym, lot, sl, tp1, magic, StringSubstr(cmt,0,25), entry);
        return;
    }

    // ── CLOSE ──────────────────────────────────────────────────────────────
    if (action == CMD_CLOSE) {
        int    ticket = (int)JiGet(json, "ticket");
        double lot    = JdGet(json, "lot");
        if (ticket <= 0) {
            SendError(4003, "CLOSE: ticket si sahihi", json); return;
        }
        ExecuteClose(ticket, lot);
        return;
    }

    // ── CLOSE_ALL ──────────────────────────────────────────────────────────
    if (action == CMD_CLOSE_ALL) {
        string sym = JsGet(json, "symbol");
        ExecuteCloseAll(sym);
        return;
    }

    // ── MODIFY ─────────────────────────────────────────────────────────────
    if (action == CMD_MODIFY || action == CMD_SET_SL || action == CMD_SET_TP) {
        int    ticket = (int)JiGet(json, "ticket");
        double new_sl = JdGet(json, "sl");
        double new_tp = JdGet(json, "tp1");
        if (action == CMD_SET_SL) new_tp = 0;
        if (action == CMD_SET_TP) new_sl = 0;
        if (ticket <= 0) {
            SendError(4004, "MODIFY: ticket si sahihi", json); return;
        }
        ExecuteModify(ticket, new_sl, new_tp);
        return;
    }

    if (DebugMode) Print("⚠️ Amri isiyojulikana: ", action);
}

void ReadCommands() {
    ZmqMsg msg;
    while (g_pull.recv(msg, ZMQ_DONTWAIT)) {
        string json = msg.getData();
        if (json != "") ProcessCmd(json);
    }
}

void HandleRPC() {
    ZmqMsg req;
    if (!g_rep.recv(req, ZMQ_DONTWAIT)) return;

    string method = JsGet(req.getData(), "method");
    StringToUpper(method);

    string reply = "";
    if (method == "PING") {
        reply = Jw(
            Js("status",     "PONG")         + "," +
            Js("account_id", g_account_id)   + "," +
            Ji("time",       TimeCurrent())
        );
    } else if (method == "GET_STATUS") {
        reply = Jw(
            Js ("status",     "RUNNING")              + "," +
            Js ("account_id", g_account_id)            + "," +
            Js ("ea_version", EA_VERSION)             + "," +
            Js ("broker",     g_broker_str)           + "," +
            Jd ("balance",    AccountBalance(),    2)  + "," +
            Jd ("equity",     AccountEquity(),     2)  + "," +
            Ji ("orders",     OrdersTotal())           + "," +
            Ji ("sent",       g_total_sent)            + "," +
            Ji ("received",   g_total_received)        + "," +
            Ji ("executed",   g_total_executed)        + "," +
            Ji ("errors",     g_errors)                + "," +
            Jb ("daily_limit",g_daily_limit_hit)
        );
    } else {
        reply = Jw(Js("error", "Method haijulikani: " + method));
    }

    ZmqMsg rep(reply);
    g_rep.send(rep);
}

//+------------------------------------------------------------------+
//|  NEW BAR DETECTION — MT4                                         |
//+------------------------------------------------------------------+

void CheckNewBars() {
    if (!SendOHLCV) return;
    string sym = Symbol();

    for (int i = 0; i < g_tf_count; i++) {
        int      tf       = TFFromStr(g_tfs[i]);
        datetime bar_time = (datetime)iTime(sym, tf, 0);

        if (bar_time > g_last_bar[i]) {
            g_last_bar[i] = bar_time;
            SendBar(sym, g_tfs[i]);
        }
    }
}

//+------------------------------------------------------------------+
//|  DAILY LOSS GUARD                                                |
//+------------------------------------------------------------------+

void CheckDailyLoss() {
    if (g_day_start_bal <= 0) return;

    double equity    = AccountEquity();
    double daily_loss= g_day_start_bal - equity;
    double loss_pct  = daily_loss / g_day_start_bal * 100.0;

    if (loss_pct >= MaxDailyLossPct && !g_daily_limit_hit) {
        g_daily_limit_hit = true;
        Print("🚨 DAILY LOSS LIMIT: ", DoubleToString(loss_pct,2),
              "% >= ", MaxDailyLossPct, "%");
        SendError(9001,
            "DAILY_LOSS_LIMIT: " + DoubleToString(loss_pct,2) + "%",
            DoubleToString(equity,2));
    }

    // Reset kwa siku mpya
    static datetime last_day = 0;
    datetime today = (datetime)((long)TimeCurrent() / 86400 * 86400);
    if (today != last_day) {
        last_day          = today;
        g_day_start_bal   = AccountBalance();
        g_daily_limit_hit = false;
        Print("📅 Siku mpya — balance: ", g_day_start_bal);
    }
}

//+------------------------------------------------------------------+
//|  CHART COMMENT — Status display                                  |
//+------------------------------------------------------------------+

void UpdateComment() {
    string conn   = g_connected ? "✅ CONNECTED" : "❌ DISC.";
    string daily  = g_daily_limit_hit ? " ⚠️LIMIT" : "";
    string emerg  = EmergencyStop     ? " 🚫STOP"  : "";

    Comment(
        "🤖 NanoBot AI MT4 v" + EA_VERSION + "\n" +
        "━━━━━━━━━━━━━━━━━━━━━\n" +
        "Account  : " + g_account_id + "\n" +
        "Broker   : " + g_broker_str + "\n" +
        "Python   : " + conn + "\n" +
        "Balance  : $" + DoubleToString(AccountBalance(), 2) + daily + emerg + "\n" +
        "Equity   : $" + DoubleToString(AccountEquity(),  2) + "\n" +
        "Orders   : " + IntegerToString(OrdersTotal()) + "\n" +
        "━━━━━━━━━━━━━━━━━━━━━\n" +
        "Sent     : " + IntegerToString(g_total_sent)      + "\n" +
        "Received : " + IntegerToString(g_total_received)  + "\n" +
        "Executed : " + IntegerToString(g_total_executed)  + "\n" +
        "Errors   : " + IntegerToString(g_errors)
    );
}

//+------------------------------------------------------------------+
//|  EA LIFECYCLE — MT4                                              |
//+------------------------------------------------------------------+

int OnInit() {
    Print("═══════════════════════════════════════════════════");
    Print(" NanoBot AI MT4 EA — v", EA_VERSION);
    Print(" Universal MT4 Bridge (Any Broker)");
    Print("═══════════════════════════════════════════════════");

    // Detect broker na account
    g_broker_str = DetectBroker();
    g_account_id = BuildAccountID();

    Print("Broker     : ", g_broker_str);
    Print("Account ID : ", g_account_id);
    Print("Server     : ", AccountServer());
    Print("Login      : ", AccountNumber());
    Print("Currency   : ", AccountCurrency());
    Print("Balance    : ", AccountBalance());
    Print("Leverage   : 1:", AccountLeverage());

    // Parse timeframes
    ParseTimeframes();
    Print("Timeframes : ", Timeframes, " (", g_tf_count, " TFs)");

    // Init ZeroMQ
    if (!InitSockets()) {
        Print("❌ ZeroMQ imeshindwa — angalia DLL na Python server");
        return INIT_FAILED;
    }

    // Set initial values
    g_day_start_bal  = AccountBalance();
    g_last_heartbeat = TimeCurrent();
    g_last_acct_info = TimeCurrent();

    // Tuma taarifa za kuanza
    Sleep(200);
    SendAccountInfo();
    Sleep(100);
    SendHeartbeat();
    Sleep(100);
    SendAllOrders();

    // Timer
    EventSetTimer(1);

    Print("✅ NanoBot MT4 EA imeanza vizuri!");
    Print("   Ports: DATA=", DataPort, " CMD=", CmdPort,
          " SIG=", SignalPort, " RPC=", RpcPort);
    Print("═══════════════════════════════════════════════════");

    return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) {
    EventKillTimer();

    // Taarifa ya kuzimika
    string msg = Jw(
        Js("type",       MSG_STATUS)     + "," +
        Js("account_id", g_account_id)  + "," +
        Js("status",     "STOPPED")     + "," +
        Ji("reason",     reason)        + "," +
        Ji("time",       TimeCurrent())
    );
    Send(msg);
    Sleep(300);

    CloseSockets();
    Comment("");
    Print("NanoBot MT4 EA imesimama. Sababu: ", reason);
}

void OnTick() {
    // Soma commands
    ReadCommands();

    // Tuma tick (na throttle)
    if (SendTicks) {
        g_tick_counter++;
        if (g_tick_counter >= TickSendInterval) {
            g_tick_counter = 0;
            SendTick(Symbol());
        }
    }

    // Angalia bars mpya
    CheckNewBars();

    // Update display
    UpdateComment();
}

void OnTimer() {
    ReadCommands();
    HandleRPC();

    if (TimeCurrent() - g_last_heartbeat >= HeartbeatSec) {
        SendHeartbeat();
    }
    if (TimeCurrent() - g_last_acct_info >= AccountInfoSec) {
        SendAccountInfo();
    }
    CheckDailyLoss();
}

// MT4 trade event (inaitwa baada ya kila order event)
void OnTrade() {
    // Angalia orders zilizobadilika
    static int last_total = 0;
    int current_total     = OrdersTotal();

    if (current_total != last_total) {
        last_total = current_total;
        // Tuma updates kwa zote
        for (int i = 0; i < OrdersTotal(); i++) {
            if (!OrderSelect(i, SELECT_BY_POS)) continue;
            if (OrderCloseTime() > 0)            continue;
            int type = OrderType();
            if (type != OP_BUY && type != OP_SELL) continue;
            if (UseOnlyMagicOrders) {
                int m = OrderMagicNumber();
                if (m < MAGIC_MIN || m > MAGIC_MAX) continue;
            }
            SendOrderUpdate(OrderTicket());
        }
    }

    // Angalia history — orders zilizofungwa hivi karibuni
    for (int i = OrdersHistoryTotal() - 1; i >= 0; i--) {
        if (!OrderSelect(i, SELECT_BY_POS, MODE_HISTORY)) continue;
        // Angalia kama ilifungwa ndani ya sekunde 5
        if (TimeCurrent() - OrderCloseTime() > 5) break;

        int m = OrderMagicNumber();
        if (UseOnlyMagicOrders && (m < MAGIC_MIN || m > MAGIC_MAX)) continue;

        // Tuma closed event
        string sym    = OrderSymbol();
        int    type   = OrderType();
        double profit = OrderProfit() + OrderSwap() + OrderCommission();
        string dir    = (type == OP_BUY) ? "BUY" : "SELL";

        string closed_msg = Jw(
            Js ("type",       MSG_TRADE)                      + "," +
            Js ("account_id", g_account_id)                   + "," +
            Ji ("ticket",     OrderTicket())                  + "," +
            Js ("symbol",     sym)                            + "," +
            Js ("action",     "CLOSED")                       + "," +
            Js ("direction",  dir)                            + "," +
            Jb ("success",    true)                           + "," +
            Jd ("fill_price", OrderClosePrice(), 8)            + "," +
            Jd ("profit",     profit, 2)                      + "," +
            Ji ("magic",      m)                              + "," +
            Ji ("time",       (long)OrderCloseTime())
        );
        Send(closed_msg);
        break;   // Moja kwa mara
    }
}

//+------------------------------------------------------------------+
//|  END OF MT4 EA                                                   |
//+------------------------------------------------------------------+
