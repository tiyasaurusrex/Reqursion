import express from "express";
import { reqursion } from "reqursion";
const app=express();
app.use(express.json({limit:"256kb"}));
app.use(reqursion({apiKey:process.env.REQURSION_API_KEY,endpoint:process.env.REQURSION_ENDPOINT}));
app.get("/health",(_req,res)=>res.json({status:"ok"}));
app.post("/api/orders",(req,res)=>res.json({order_id:1042,total:req.body?.coupon==="SAVE20"?800:1000}));
app.listen(9001,()=>console.log("Express demo listening on http://localhost:9001"));
