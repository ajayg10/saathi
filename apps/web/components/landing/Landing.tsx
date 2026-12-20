import Image from "next/image";
import Link from "next/link";
import { fontVars } from "./fonts";
import HeroSnow from "./HeroSnow";
import MobileMenu from "./MobileMenu";
import s from "./landing.module.css";
import { HeroWeatherCard, TodaySection, WeatherProvider } from "./weather";

const ROUTES = {
  aasra: "/aasra/report",
  saathi: "/saathi/profiles/new",
  saathiHome: "/saathi/dashboard",
  demo: "/aasra/control",
};

const MARQUEE = ["Check on elders living alone", "Rescue people sleeping outside", "Know tonight's cold", "Never sleep with an angithi in a closed room"];

const STEPS = [
  { n: "01", title: "Report", text: "A photo and location from anyone, or a Hindi voice note." },
  { n: "02", title: "Triage", text: "AI reads the scene; a fixed formula sets the priority from the cues and tonight’s low." },
  { n: "03", title: "Hold a bed", text: "The nearest shelter of the right type holds a bed in one transaction." },
  { n: "04", title: "Dispatch", text: "The nearest free van has 5 minutes to accept, or the job moves on." },
  { n: "05", title: "Safe", text: "Pickup, arrival, and a message back to the person who cared." },
];

const SERVICES = [
  ["Step Functions", "Waits for crews, with deadlines"],
  ["Amazon Bedrock", "Reads the photo and the note"],
  ["Amazon Rekognition", "Finds faces to blur"],
  ["Amazon DynamoDB", "Holds beds with no double booking"],
  ["Amazon Location", "Drive times to shelters and vans"],
  ["Polly and Transcribe", "Hindi voice check-ins"],
  ["API Gateway", "Live updates over WebSocket"],
  ["EventBridge Scheduler", "Nightly check-ins and re-checks"],
];

const NIGHT = [
  ["7:00 PM", "The city gets its warning", "Winter Today turns amber: cold wave tonight, a low of 4°C, dense fog after midnight."],
  ["9:00 PM", "A daily check-in call", "Saathi rings a mother living alone. She presses 1. Her son sleeps easy."],
  ["11:40 PM", "Someone is noticed", "A passer-by sends one photo from under a flyover. The face is blurred before it is saved."],
  ["1:05 AM", "Warm, and inside", "A shelter holds a bed, a crew brings a blanket, and the case closes quietly."],
];

const WHO = [
  ["sketch-home.jpg", "Sketch of a home with a lit window and a diya", "Families", "Set up nightly check-ins for a parent living alone, and get a call when they need you."],
  ["sketch-lamp.jpg", "Sketch of a street lamp beside a bench", "Passers-by", "See someone out in the cold? One photo, no app to install, and you hear back the same night."],
  ["sketch-van.jpg", "Sketch of a rescue van with blankets", "Rescue crews", "One job at a time on any phone: where to go, which bed is waiting, and a clock on every step."],
  ["sketch-shelter.jpg", "Sketch of a night shelter with beds", "Night shelters", "Live bed counts, so no bed sits empty while someone sleeps on the pavement."],
];

const FLAKES = Array.from({ length: 40 }, (_, i) => ({
  left: `${(i * 37) % 100}%`,
  top: `${(i * 53) % 100}%`,
  width: 3 + ((i * 7) % 5),
  height: 3 + ((i * 7) % 5),
  animationDuration: `${9 + ((i * 3) % 9)}s`,
  animationDelay: `-${i % 9}s`,
}));

const DRIFT = "M0 40V24h40v-8h40v8h60v-12h40v12h80v-8h60v8h80v-16h40v16h100v-8h40v8h80v-12h60v12h80v-8h40v8h100v-16h40v16h80v-8h60v8h80v-12h40v12h80v8z";

function Logo({ size = 34 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 34 34" aria-hidden="true">
      <circle cx="17" cy="17" r="15" fill="none" stroke="#DCEBF7" strokeWidth="1.6" />
      <path d="M17 5v24M6.6 11l20.8 12M6.6 23l20.8-12" stroke="#DCEBF7" strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="17" cy="17" r="4" fill="#E9A23B" />
    </svg>
  );
}

function Drift({ fill, top = false }: { fill: string; top?: boolean }) {
  return (
    <svg className={`${s.drift} ${top ? s.driftTop : ""}`} aria-hidden="true" viewBox="0 0 1440 40" preserveAspectRatio="none">
      <path d={DRIFT} fill={fill} />
    </svg>
  );
}

const iconStroke = { fill: "none", stroke: "#F4F8FB", strokeWidth: 2 };

export default function Landing() {
  return (
    <div className={`${fontVars} ${s.landing}`}>
      <WeatherProvider>
        <header className={s.header}>
          <div className={`${s.wrap} ${s.headerRow}`}>
            <a href="#top" className={s.brand}>
              <Logo />
              solstice
            </a>
            <span className={`${s.tagline} ${s.hideSm}`}>
              WINTER SAFETY
              <br />
              FOR THE LONG NIGHTS
            </span>
            <nav className={`${s.nav} ${s.hideSm}`} aria-label="Landing">
              <a href="#today">Winter Today</a>
              <Link href={ROUTES.saathiHome}>Saathi</Link>
              <Link href={ROUTES.aasra}>Aasra</Link>
              <a href="#how">How it works</a>
            </nav>
            <div className={`${s.headerCtas} ${s.hideSm}`}>
              <Link href={ROUTES.demo} className={`${s.btn} ${s.btnLight} ${s.headerDemo}`}>▶ Try the demo</Link>
              <Link href={ROUTES.aasra} className={`${s.btn} ${s.btnIce} ${s.headerReport}`}>Report someone ↗</Link>
            </div>
            <MobileMenu
              items={[
                { label: "Winter Today", href: "#today" },
                { label: "Saathi", href: ROUTES.saathiHome, route: true },
                { label: "Aasra", href: ROUTES.aasra, route: true },
                { label: "▶ Try the demo", href: ROUTES.demo, route: true },
                { label: "Report someone ↗", href: ROUTES.aasra, route: true, primary: true },
              ]}
            />
          </div>
        </header>

        <main id="main-content">
          <section id="top" className={s.hero}>
            <HeroSnow />
            <Image className={`${s.side} ${s.sideLeft} ${s.hideSm}`} src="/landing/side-jharokha.jpg" alt="" aria-hidden="true" width={700} height={1050} sizes="250px" priority />
            <Image className={`${s.side} ${s.sideRight} ${s.mirror} ${s.hideSm}`} src="/landing/side-haveli.jpg" alt="" aria-hidden="true" width={700} height={1050} sizes="250px" priority />
            <div className={`${s.wrap} ${s.heroInner}`}>
              <div className={s.heroText}>
                <p className={s.eyebrow}><span style={{ color: "#E9A23B" }}>■</span> 01 — The long nights</p>
                <h1 className={s.h1}>
                  Winter nights are long. No one should face them <span className={s.underline}>alone.</span>
                </h1>
                <p className={s.heroLead}>
                  Solstice checks on elders living alone, gets people sleeping out in the cold into a warm bed, and tells everyone how dangerous tonight will be.
                </p>
                <div className={s.tiles}>
                  <Link href={ROUTES.aasra} className={`${s.tile} ${s.tileDark}`}>
                    <span className={s.tileIcon} style={{ background: "#E9A23B" }}>
                      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="#0E2A47" strokeWidth="2.2"><path d="M3 11l9-7 9 7v10H3z" /><path d="M9 21v-6h6v6" /></svg>
                    </span>
                    <span className={s.tileText}>
                      <span className={s.tileKicker} style={{ color: "#9CC3E4" }}>AASRA · आसरा</span>
                      <span className={s.tileTitle}>Report someone in the cold</span>
                    </span>
                  </Link>
                  <Link href={ROUTES.saathi} className={`${s.tile} ${s.tileLight}`}>
                    <span className={s.tileIcon} style={{ background: "#DCEBF7" }}>
                      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="#0E2A47" strokeWidth="2.2"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2" /></svg>
                    </span>
                    <span className={s.tileText}>
                      <span className={s.tileKicker} style={{ color: "#2F6FAD" }}>SAATHI · साथी</span>
                      <span className={s.tileTitle}>Set up a check-in</span>
                    </span>
                  </Link>
                </div>
                <div className={s.demoRow}>
                  <Link href={ROUTES.demo} className={s.demoLink}>
                    <span className={s.demoPlay} aria-hidden="true">▶</span>
                    Try the live demo
                  </Link>
                  <span className={s.demoNote}>A simulated cold night in Delhi · no sign-up</span>
                </div>
              </div>
              <div className={s.heroMedia}>
                <div className={s.offset} aria-hidden="true" />
                <Image
                  className={s.heroImg}
                  src="/landing/hero-shelter-lane.jpg"
                  alt="A foggy winter lane at night; a folded blanket and a cup of chai wait on the step of a lit night shelter"
                  width={1400}
                  height={1050}
                  sizes="(max-width: 760px) 100vw, 620px"
                  priority
                />
                <HeroWeatherCard />
                <div className={s.stamp} aria-hidden="true">✳<br />STAY<br />WARM</div>
                <p className={`${s.hand} ${s.heroNote}`}>no one left out in the cold ↑</p>
              </div>
            </div>
            <Drift fill="#FFFFFF" />
          </section>

          <div className={s.marquee}>
            <div className={s.track}>
              {[0, 1].map((copy) =>
                MARQUEE.map((text) => (
                  <span key={`${copy}-${text}`} style={{ display: "contents" }} aria-hidden={copy === 1}>
                    <span>{text}</span>
                    <span className={s.star} aria-hidden="true">✳</span>
                  </span>
                ))
              )}
            </div>
          </div>

          <TodaySection />

          <section className={s.problem} aria-labelledby="problem-title">
            <Image className={`${s.moon} ${s.hideSm}`} style={{ left: 0 }} src="/landing/side-moonrise.jpg" alt="" aria-hidden="true" width={560} height={823} sizes="300px" />
            <Image className={`${s.moon} ${s.mirror} ${s.hideSm}`} style={{ right: 0 }} src="/landing/side-moonrise.jpg" alt="" aria-hidden="true" width={560} height={823} sizes="300px" />
            <div className={`${s.wrap} ${s.stack}`}>
              <div className={s.center}>
                <p className={s.eyebrow}>03 — The problem</p>
                <h2 id="problem-title" className={s.h2} style={{ maxWidth: 820 }}>Winter&apos;s danger is quiet. Nobody notices until morning.</h2>
              </div>
              <div className={s.cards3}>
                <div className={s.problemCard}>
                  <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                    <span className={s.num}>01</span>
                    <span className={s.iconDot}><svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" {...iconStroke}><circle cx="12" cy="7" r="4" /><path d="M5 21c1-4 3.5-6 7-6s6 2 7 6" /></svg></span>
                  </div>
                  <h3>Elders living alone</h3>
                  <p>A broken heater, a fall, a fever. Their children live in another city and nobody checks until the next day.</p>
                </div>
                <div className={s.problemCard}>
                  <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                    <span className={s.num}>02</span>
                    <span className={s.iconDot}><svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" {...iconStroke}><path d="M3 18h18M5 18c0-3 3-5 7-5s7 2 7 5M8 10a4 4 0 0 1 8 0" /></svg></span>
                  </div>
                  <h3>People sleeping outside</h3>
                  <p>474 homeless people died in Delhi in 56 days one winter, some a few kilometres from shelters with empty beds.</p>
                  <p className={s.source}>Source: IDR, Nov 2024–Jan 2025</p>
                </div>
                <div className={s.problemCard}>
                  <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                    <span className={s.num}>03</span>
                    <span className={s.iconDot}><svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" {...iconStroke}><path d="M12 3c2 4 6 6 6 11a6 6 0 0 1-12 0c0-3 2-5 3-7 1 2 2 3 3 3 0-3-1-5 0-7z" /></svg></span>
                  </div>
                  <h3>Closed-room heaters</h3>
                  <p>Nine in ten fatal carbon-monoxide cases in one AIIMS study came in November to February, mostly from heating in closed rooms.</p>
                  <p className={s.source}>Source: AIIMS study, PMC</p>
                </div>
              </div>
            </div>
          </section>

          <section id="saathi" className={s.dark} aria-labelledby="services-title">
            <Image className={s.flyover} src="/landing/section04-flyover-night.jpg" alt="" aria-hidden="true" width={2172} height={724} sizes="100vw" />
            <div className={`${s.wrap} ${s.servicesInner}`}>
              <div className={s.servicesHead}>
                <div style={{ display: "flex", flexDirection: "column", gap: 16, maxWidth: 640 }}>
                  <p className={s.eyebrow} style={{ color: "#9CC3E4" }}><span style={{ color: "#E9A23B" }}>●</span> 04 / Two services, one night watch</p>
                  <h2 id="services-title" className={`${s.h2} ${s.servicesH2}`}>
                    Someone checking in. <span style={{ color: "#9CC3E4" }}>Somewhere warm to go.</span>
                  </h2>
                </div>
                <p className={s.servicesLead}>Both feed one live control room, so a coordinator sees every elder who didn&apos;t answer and every person still out in the cold.</p>
              </div>
              <div className={s.svcRow}>
                <div className={s.svc}>
                  <div className={s.svcTop}><p className={s.eyebrow} style={{ color: "#9CC3E4" }}>Saathi · साथी</p><span>Elder check-ins</span></div>
                  <h3>A voice that checks in every cold night.</h3>
                  <div className={s.bubbles}>
                    <div className={s.bubbleIn} lang="hi">नमस्ते! आज रात बहुत ठंड है। क्या आपका हीटर ठीक चल रहा है?</div>
                    <div className={s.bubbleOut} lang="hi">बहुत ठंड लग रही है, हीटर खराब है।</div>
                    <div className={s.alert}>⚠ Needs help · calling family now</div>
                  </div>
                  <ol className={s.steps3}>
                    <li><span>01</span>Scheduled Hindi or English check-in, by voice</li>
                    <li><span>02</span>No answer or a worrying reply opens an incident</li>
                    <li><span>03</span>Family gets a phone call; press 1 to respond</li>
                  </ol>
                  <Link href={ROUTES.saathi} className={`${s.btn} ${s.btnIce} ${s.btnSky}`} style={{ alignSelf: "flex-start" }}>Set up a check-in</Link>
                </div>
                <div id="aasra" className={s.svc}>
                  <div className={s.svcTop}><p className={s.eyebrow} style={{ color: "#9CC3E4" }}>Aasra · आसरा</p><span>Cold-night rescue</span></div>
                  <h3>One photo. A held bed. A van on its way.</h3>
                  <div className={s.job} aria-label="Example rescue job (simulated)">
                    <div className={s.jobRow}><span className={s.mono12}>Case AS-0142 · Van 2</span><span className={s.prio}>P 87</span></div>
                    <p style={{ margin: 0, fontSize: 15, color: "#0E2A47" }}>Elderly · no blanket · 4° tonight</p>
                    <div className={s.jobRow}><span>Bed held · Shelter 05</span><span className={s.mono12} style={{ fontWeight: 700, color: "#2F6FAD" }}>0:42 to accept</span></div>
                    <span className={s.fakeBtn} aria-hidden="true">Accept job</span>
                  </div>
                  <ol className={s.steps3}>
                    <li><span>01</span>Anyone reports with a photo; faces are blurred first</li>
                    <li><span>02</span>A bed is held and the nearest van assigned</li>
                    <li><span>03</span>No reply in time? It moves to the next van by itself</li>
                  </ol>
                  <Link href={ROUTES.aasra} className={`${s.btn} ${s.btnIce} ${s.btnSky}`} style={{ alignSelf: "flex-start" }}>Report someone in the cold ↗</Link>
                </div>
              </div>
            </div>
          </section>

          <section id="case" className={s.case} aria-labelledby="case-title">
            <Image className={`${s.sideCase} ${s.hideSm}`} style={{ left: 0 }} src="/landing/side-haveli.jpg" alt="" aria-hidden="true" width={700} height={1050} sizes="230px" />
            <Image className={`${s.sideCase} ${s.mirror} ${s.hideSm}`} style={{ right: 0 }} src="/landing/side-jharokha.jpg" alt="" aria-hidden="true" width={700} height={1050} sizes="230px" />
            <div className={`${s.wrap} ${s.split}`}>
              <div className={s.splitText}>
                <p className={s.eyebrow}>05 — Inside a case</p>
                <h2 id="case-title" className={s.h2}>
                  AI reads the scene. <span style={{ textDecoration: "underline", textDecorationColor: "#9CC3E4", textDecorationThickness: 5, textUnderlineOffset: 7 }}>Code decides.</span>
                </h2>
                <p className={s.lead}>Bedrock spots the cues a person would: elderly, no blanket, lying on the ground. A fixed formula turns them into a priority, and resources are allocated by rules anyone can audit.</p>
                <div className={s.note}>
                  <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="#2F6FAD" strokeWidth="2" style={{ flex: "none", marginTop: 1 }}><circle cx="12" cy="12" r="10" /><path d="M12 8v5M12 16h.01" /></svg>
                  <span><b>Important:</b> the priority score guides the crew. It is not a medical assessment, and a person always confirms on the ground.</span>
                </div>
              </div>
              <div className={s.splitMedia}>
                <div className={s.offset} style={{ borderRadius: 12 }} aria-hidden="true" />
                <div className={s.panel}>
                  <div className={s.panelTop}>
                    <div>
                      <p className={s.eyebrow} style={{ fontSize: 11, color: "#4A6178" }}>Solstice · Case panel</p>
                      <p style={{ margin: "4px 0 0", fontFamily: "var(--head)", fontWeight: 700, fontSize: 20 }}>Case AS-0142</p>
                    </div>
                    <span className={s.mono12} style={{ fontSize: 11, border: "1px solid #BFD9EE", borderRadius: 4, padding: "4px 8px", color: "#4A6178" }}>SIMULATED</span>
                  </div>
                  <div className={s.panelBody}>
                    <div className={`${s.row} ${s.rowWarm}`}><span>PRIORITY</span><b style={{ color: "#6B3E05" }}>87 / 100 · HIGH</b></div>
                    <div className={s.row}><span>TRIAGE</span><b>AI · CHECKED BY RULES</b></div>
                    <div className={s.row}><span>TONIGHT&apos;S LOW</span><b style={{ color: "#2F6FAD" }}>4°C · COLD-WAVE LEVEL</b></div>
                    <div className={s.row}><span>BED</span><b>HELD · SHELTER 05</b></div>
                    <div className={`${s.row} ${s.rowDark}`}><span>DEADLINE</span><b>VAN 2 · 0:42 TO ACCEPT</b></div>
                    <p className={s.source} style={{ margin: "8px 0 0", color: "#4A6178" }}>Cues spotted</p>
                    <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                      {["Elderly", "No blanket", "Lying on the ground", "Face blurred"].map((c) => <span key={c} className={s.cue}>{c}</span>)}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </section>

          <section id="network" className={s.network} aria-labelledby="network-title">
            <div className={`${s.wrap} ${s.networkInner}`}>
              <div className={s.center} style={{ gap: 14 }}>
                <p className={s.eyebrow}>06 — One network</p>
                <h2 id="network-title" className={s.h2}>Everyone who can help, finally connected.</h2>
                <p className={s.lead} style={{ maxWidth: 600 }}>Families, passers-by, rescue crews and night shelters already want to help. Solstice gives them one shared picture of the night.</p>
              </div>
              <div className={s.netRow}>
                {[WHO.slice(0, 2), WHO.slice(2)].map((col, ci) => (
                  <div key={ci} className={s.netCol} style={{ order: ci === 0 ? 0 : 2 }}>
                    {col.map(([img, alt, title, text]) => (
                      <div key={title} className={s.who}>
                        <Image className={s.sketch} src={`/landing/${img}`} alt={alt} width={420} height={420} sizes="104px" />
                        <div><h3>{title}</h3><p>{text}</p></div>
                      </div>
                    ))}
                  </div>
                ))}
                <div className={`${s.hub} ${s.hideSm}`} style={{ order: 1 }} aria-hidden="true">
                  <div className={s.ring1} />
                  <div className={s.ring2} />
                  <div className={s.core}>
                    <svg width="44" height="44" viewBox="0 0 34 34"><path d="M17 5v24M6.6 11l20.8 12M6.6 23l20.8-12" stroke="#DCEBF7" strokeWidth="1.8" strokeLinecap="round" /><circle cx="17" cy="17" r="4" fill="#E9A23B" /></svg>
                  </div>
                  <span className={s.arrow} style={{ left: -14 }}>←</span>
                  <span className={s.arrow} style={{ right: -14 }}>→</span>
                </div>
              </div>
              <div className={s.banner}>
                <Image className={s.bannerImg} src="/landing/banner-city-night.jpg" alt="" aria-hidden="true" width={2172} height={724} sizes="(max-width: 1240px) 100vw, 1176px" />
                <p className={s.eyebrow} style={{ position: "relative", color: "#9CC3E4", fontSize: 12 }}>✳ What it adds up to</p>
                <p className={s.bannerText}>
                  Every answered check-in and every held bed is one less person facing the night <span className={s.amberLine}>alone.</span>
                </p>
              </div>
            </div>
          </section>

          <section id="how" className={`${s.how} ${s.hideSm}`} aria-labelledby="how-title">
            <div className={`${s.wrap} ${s.howInner}`}>
              <div style={{ display: "flex", flexDirection: "column", gap: 16, maxWidth: 760 }}>
                <p className={s.eyebrow}>07 — How a rescue works</p>
                <h2 id="how-title" className={s.h2}>Every step has a deadline. Silence never gets lost.</h2>
              </div>
              <div style={{ position: "relative" }}>
                <div className={`${s.dash} ${s.hideSm}`} aria-hidden="true" />
                <ol className={s.stepsRow} style={{ listStyle: "none", margin: 0, padding: 0 }}>
                {STEPS.map((step) => (
                  <li key={step.n} className={s.step}>
                    <span className={s.stepNum}>{step.n}</span>
                    <h3>{step.title}</h3>
                    <p>{step.text}</p>
                  </li>
                ))}
                </ol>
              </div>
            </div>
          </section>

          <section id="film" className={s.film} aria-labelledby="film-title">
            <div className={`${s.wrap} ${s.split}`}>
              <div className={s.splitText} style={{ flex: "1 1 400px", gap: 18 }}>
                <p className={s.eyebrow}>08 — One night with Solstice</p>
                <h2 id="film-title" className={s.h2}>From the first chill to a warm bed.</h2>
                <div style={{ marginTop: 8 }}>
                  {NIGHT.map(([time, title, text]) => (
                    <div key={time} className={s.time}>
                      <span>{time}</span>
                      <div><b>{title}</b><p>{text}</p></div>
                    </div>
                  ))}
                </div>
              </div>
              <div className={s.splitMedia} style={{ flex: "1 1 560px" }}>
                <div className={s.offsetNavy} aria-hidden="true" />
                <video className={s.video} src="/landing/solstice-film.mp4" poster="/landing/film-poster.jpg" autoPlay muted loop playsInline preload="metadata" aria-label="A winter night with Solstice, short film without sound" />
                <span className={s.tag}>● A winter night · film</span>
                <p className={`${s.hand} ${s.filmNote}`}>every long night ends in morning ↑</p>
              </div>
            </div>
          </section>

          <section id="aws" className={s.aws} aria-labelledby="aws-title">
            <div className={`${s.wrap} ${s.split}`} style={{ alignItems: "flex-start" }}>
              <div className={s.splitText} style={{ flex: "1 1 380px", gap: 18 }}>
                <p className={s.eyebrow}>09 — Built on AWS</p>
                <h2 id="aws-title" className={s.h2} style={{ fontSize: "min(44px, 9vw)" }}>The cloud waits for people, so they don&apos;t wait in the cold.</h2>
                <p className={s.lead} style={{ fontSize: 16 }}>Every case is a Step Functions workflow that pauses for a crew&apos;s reply and moves on by itself when the deadline passes. AI reads the scene; plain code decides who gets which bed.</p>
              </div>
              <div className={s.awsGrid}>
                {SERVICES.map(([name, job]) => (
                  <div key={name} className={s.awsItem}><b>{name}</b><span>{job}</span></div>
                ))}
              </div>
            </div>
          </section>

          <section className={s.dignity} aria-labelledby="dignity-title">
            <div className={`${s.wrap} ${s.dignityInner}`}>
              <div className={s.center}>
                <p className={s.eyebrow}>10 — Dignity by default</p>
                <h2 id="dignity-title" className={s.h2} style={{ fontSize: "min(44px, 9vw)" }}>Help people without exposing them.</h2>
              </div>
              <div className={s.promises}>
                {["✓ Faces blurred before storage", "✓ Photos deleted after 24 h", "✓ No names collected", "✓ Reporters never see the exact location", "✓ Refusing a shelter is respected"].map((p) => <span key={p}>{p}</span>)}
              </div>
              <div className={s.wide}>
                <div className={s.offsetNavy} style={{ inset: "14px -14px -14px 14px" }} aria-hidden="true" />
                <Image className={s.wideImg} src="/landing/warmth-hands.jpg" alt="Gloved hands pass a wool blanket and a cup of chai into the hands of an elderly person; no faces shown" width={1448} height={620} sizes="(max-width: 1000px) 100vw, 1000px" />
                <span className={`${s.tag} ${s.tagBottom}`}>Warmth, not a camera</span>
              </div>
            </div>
            <Image className={s.rooftops} src="/landing/rooftops-strip.jpg" alt="" aria-hidden="true" width={2172} height={470} sizes="100vw" />
          </section>

          <section id="report" className={s.cta} aria-labelledby="cta-title">
            <Image className={s.ctaBg} src="/landing/cta-foggy-street.jpg" alt="" aria-hidden="true" fill sizes="100vw" />
            <div className={s.ctaShade} aria-hidden="true" />
            <div className={s.flakes} aria-hidden="true">
              {FLAKES.map((f, i) => <span key={i} className={s.flake} style={f} />)}
            </div>
            <Drift fill="#F4F8FB" top />
            <div className={s.ctaInner}>
              <p className={s.eyebrow} style={{ color: "#9CC3E4", fontSize: 12 }}>Tonight, in your city</p>
              <h2 id="cta-title" className={`${s.h2} ${s.ctaH2}`}>
                Someone out there needs <span className={s.amberLine} style={{ textDecorationThickness: 5, textUnderlineOffset: 9 }}>you</span> tonight.
              </h2>
              <p className={s.ctaLead}>See someone out in the cold, or worried about an elder living alone? It takes less than a minute.</p>
              <div className={s.ctaBtns}>
                <Link href={ROUTES.aasra} className={`${s.btn} ${s.btnIce} ${s.btnSky}`}>Report someone in the cold ↗</Link>
                <Link href={ROUTES.saathi} className={`${s.btn} ${s.btnLight} ${s.btnSky}`}>Set up a check-in</Link>
              </div>
            </div>
          </section>
        </main>

        <footer className={s.footer}>
          <div className={`${s.wrap} ${s.footerInner}`}>
            <div className={s.footCols}>
              <div className={s.footBrand}>
                <div style={{ display: "flex", alignItems: "center", gap: 12, fontFamily: "var(--head)", fontWeight: 700, fontSize: 26 }}><Logo />solstice</div>
                <p style={{ color: "#F4F8FB", fontWeight: 600, fontSize: 15 }}>Winter safety for elders, for people sleeping outside, and for everyone who wants to help.</p>
                <p>Built for WeMakeDevs × AWS Winter Hacks 2026 by team Ctrl C Ctrl V.</p>
              </div>
              <nav className={s.footCol} aria-label="Services">
                <p className={s.eyebrow} style={{ fontSize: 11.5, color: "#9CC3E4", marginBottom: 6 }}>Services</p>
                <a href="#today">Winter Today</a>
                <Link href={ROUTES.saathiHome}>Saathi check-ins</Link>
                <Link href={ROUTES.aasra}>Aasra rescue</Link>
                <Link href={ROUTES.demo}>Control room</Link>
              </nav>
              <nav className={s.footCol} aria-label="For">
                <p className={s.eyebrow} style={{ fontSize: 11.5, color: "#9CC3E4", marginBottom: 6 }}>For</p>
                <a href="#network">Families</a>
                <a href="#network">Passers-by</a>
                <a href="#network">Rescue crews</a>
                <a href="#network">Night shelters</a>
              </nav>
              <nav className={s.footCol} aria-label="Project">
                <p className={s.eyebrow} style={{ fontSize: 11.5, color: "#9CC3E4", marginBottom: 6 }}>Project</p>
                <a href="#how" className={s.hideSm}>How it works</a>
                <a href="#aws">Architecture</a>
                <a href="#film">The film</a>
                <a href="https://github.com/ajayg10/saathi" target="_blank" rel="noreferrer">GitHub</a>
              </nav>
            </div>
            <p className={s.big}>Through every long winter night.</p>
            <div className={s.legal}>
              <span>© 2026 SOLSTICE · DEMO DATA IS SIMULATED</span>
              <span>Advice, not an official IMD warning</span>
            </div>
          </div>
        </footer>
      </WeatherProvider>
    </div>
  );
}
