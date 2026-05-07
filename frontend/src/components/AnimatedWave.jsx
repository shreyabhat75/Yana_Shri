import { motion } from "framer-motion";

const barVariants = {
  animate: (i) => ({
    scaleY: [0.4, 1.2, 0.6],
    transition: {
      repeat: Infinity,
      duration: 0.8,
      delay: i * 0.1,
    },
  }),
};

const AnimatedWave = () => {
  return (
    <div className="flex items-end gap-1">
      {Array.from({ length: 8 }).map((_, i) => (
        <motion.span
          key={i}
          className="h-8 w-1 rounded-full bg-aurora-400"
          variants={barVariants}
          animate="animate"
          custom={i}
        />
      ))}
    </div>
  );
};

export default AnimatedWave;
