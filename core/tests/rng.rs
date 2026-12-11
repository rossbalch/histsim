use histsim_core::rng::{Draws, Stream};

/// Python's float.hex() back to the number.
fn from_hex(text: &str) -> f64 {
    if text == "0x0.0p+0" {
        return 0.0;
    }
    let (mantissa, exponent) = text.strip_prefix("0x1.").unwrap().split_once('p').unwrap();
    let bits = u64::from_str_radix(mantissa, 16).unwrap();
    (1.0 + bits as f64 / (1u64 << 52) as f64) * 2f64.powi(exponent.parse().unwrap())
}

#[test]
fn keyed_draws_are_pythons() {
    let mut seen = 0;
    for line in include_str!("vectors.txt").lines() {
        let f: Vec<&str> = line.split('\t').collect();
        let draws = Draws::new(f[0].parse().unwrap(), f[1], f[2].parse().unwrap(), f[3].parse().unwrap());
        for pair in &f[5..] {
            let (id, value) = pair.split_once(':').unwrap();
            assert_eq!(draws.uniform(id.parse().unwrap()).to_bits(), from_hex(value).to_bits(), "{line}");
            seen += 1;
        }
    }
    assert_eq!(seen, 48);
}

#[test]
fn streams_repeat_and_differ() {
    let take = |thing| {
        let mut s = Stream::new(1, "tongues/replace", 100, thing);
        (0..8).map(|_| s.next_u64()).collect::<Vec<_>>()
    };
    assert_eq!(take(5), take(5));
    assert_ne!(take(5), take(6));
}

#[test]
fn streams_are_even_handed() {
    let mut s = Stream::new(1, "test", 0, 0);
    let mut below = [0u32; 7];
    let mut weighted = [0u32; 4];
    for _ in 0..70_000 {
        below[s.below(7) as usize] += 1;
        weighted[s.weighted(&[1.0, 0.0, 2.0, 4.0])] += 1;
        let x = s.random();
        assert!((0.0..1.0).contains(&x));
    }
    assert!(below.iter().all(|n| n.abs_diff(10_000) < 500), "{below:?}");
    assert_eq!(weighted[1], 0);
    assert!(weighted[0].abs_diff(10_000) < 500 && weighted[2].abs_diff(20_000) < 700 && weighted[3].abs_diff(40_000) < 800, "{weighted:?}");
    let draws: Vec<f64> = (0..100_000).map(|_| s.normal()).collect();
    let mean = draws.iter().sum::<f64>() / draws.len() as f64;
    let spread = (draws.iter().map(|x| (x - mean) * (x - mean)).sum::<f64>() / draws.len() as f64).sqrt();
    assert!(mean.abs() < 0.02 && (spread - 1.0).abs() < 0.02, "mean {mean}, spread {spread}");
    let mut items: Vec<u32> = (0..100).collect();
    s.shuffle(&mut items);
    assert_ne!(items, (0..100).collect::<Vec<_>>());
    items.sort();
    assert_eq!(items, (0..100).collect::<Vec<_>>());
}
