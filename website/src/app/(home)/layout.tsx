import { HomeLayout } from 'fumadocs-ui/layouts/home';
import { homeOptions } from '@/lib/layout.shared';
import { Footer } from '@/components/landing/footer';

export default function Layout({ children }: LayoutProps<'/'>) {
  return (
    <HomeLayout {...homeOptions()}>
      {children}
      <Footer />
    </HomeLayout>
  );
}
